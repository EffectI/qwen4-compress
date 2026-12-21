// llama-moe-stats-ids: llama-moe-stats(scripts/moe_stats/moe_stats.cpp)의 복사본에 입력 형식 ids 하나만 더한 것 (2026-12-21).
//   ids : 줄마다 {"id": ..., "ids": [토큰 ID ...]}. 줄 하나가 시퀀스 하나. 토큰화하지 않고 주어진 ID 를 그대로 쓴다
//         (--ms-chunk 토큰에서 자르고, add_bos 이면 txt 와 같이 첫 토큰을 BOS 로 바꾼다). txt 와 jsonl 처리와 통계 수집은 원본과 같다.
//   논문 재표집(PAPER_PROTOCOL.md R1~R3)에서 txt 형식과 똑같은 2048토큰 조각을 골라 넣기 위해 쓴다.
// --- 아래는 원본 설명 ---
// llama-moe-stats: 층별·전문가별 라우팅 통계 수집기 (llama.cpp 소스 수정 없음)
//
// llama.cpp 의 공개 API(평가 콜백 cb_eval)만 쓴다. build_moe_ffn(src/llama-graph.cpp)이 이름을 붙이는
// 그래프 노드 세 개를 읽는다:
//   ffn_moe_argsort-<il>       [n_expert, n_tokens] I32  라우터 확률 내림차순 정렬. 앞 n_expert_used 열이 선택된 전문가
//                              (ffn_moe_topk 는 이 텐서의 view 이다)
//   ffn_moe_weights_norm-<il>  [n_expert_used, n_tokens] F32  선택 뒤 합이 1 이 되게 정규화한 라우터 가중치
//   ffn_moe_weighted-<il>      [n_embd, n_expert_used, n_tokens] F32  전문가 출력 × 가중치 (합치기 직전)
// 이 셋으로 전문가마다 (a) 선택 수, (b) 가중치 합, (c) ||가중치 × 출력|| 합 (REAP 점수의 분자),
// (d) ||출력|| 합 (= (c)의 토큰별 값 / 가중치) 을 모은다.
//
// 사용:
//   llama-moe-stats --ms-input LABEL:txt:PATH [--ms-input LABEL:jsonl:PATH ...] --ms-out OUT.json
//                   [--ms-max-tokens N] [--ms-chunk N] <llama.cpp 공통 인자: -m, --ple, -ngl, -c, -b, -ub, ...>
//   txt   : 파일 전체를 토큰화하고 --ms-chunk 토큰씩 잘라 각 조각을 독립 시퀀스로 처리 (perplexity/imatrix 방식)
//   jsonl : 줄마다 {"id": ..., "text": ...}. 줄 하나가 시퀀스 하나 (--ms-chunk 토큰에서 자름). 특수 토큰을 해석한다
//   묶음(LABEL)마다 통계를 따로 내고, 시퀀스 번호의 짝/홀로 나눈 두 절반의 통계도 함께 낸다 (분할 절반 안정성 확인용).
//
// 마지막 층은 출력 토큰만 FFN 을 계산하므로(qwen4exp crop_before_nextn) 모든 토큰을 출력으로 지정한다.

#include "arg.h"
#include "common.h"
#include "log.h"
#include "llama.h"
#include "ggml.h"
#include "ggml-backend.h"

#include <nlohmann/json.hpp>

#include <algorithm>
#include <chrono>
#include <clocale>
#include <cmath>
#include <cstdio>
#include <cstring>
#include <fstream>
#include <map>
#include <sstream>
#include <string>
#include <vector>

using json = nlohmann::ordered_json;

struct ms_input {
    std::string label;
    std::string format;
    std::string path;
};

struct acc_t {
    // [half][layer][expert]
    std::vector<double> count, wsum, reap, ean;
    std::vector<double> tokens_layer; // [half][layer]
    int L = 0, E = 0;
    void init(int L_, int E_) {
        L = L_; E = E_;
        count.assign(2 * L * E, 0.0); wsum.assign(2 * L * E, 0.0);
        reap.assign(2 * L * E, 0.0);  ean.assign(2 * L * E, 0.0);
        tokens_layer.assign(2 * L, 0.0);
    }
    size_t idx(int h, int il, int e) const { return ((size_t) h * L + il) * E + e; }
};

struct ms_state {
    int n_layer = 0;
    int n_expert = 0;
    int n_used = 0;
    int half = 0;           // 현재 시퀀스가 속한 절반 (0 = 짝수 번째, 1 = 홀수 번째)
    acc_t * acc = nullptr;
    // 층별로 이번 ubatch 의 선택 번호를 보관 (weights/weighted 가 같은 층의 같은 ubatch 에서 뒤따른다)
    std::vector<std::vector<int32_t>> ids;   // [layer][n_tokens * n_used]
    std::vector<std::vector<float>>   wts;   // [layer][n_tokens * n_used]
    std::vector<int64_t> ids_ntok;
    std::vector<int64_t> wts_ntok;
    std::vector<uint8_t> buf;
    // 검사 값
    int64_t bad_ids = 0;          // 범위 밖이거나 한 토큰 안에서 중복된 선택
    double  max_wsum_dev = 0.0;   // |토큰별 가중치 합 - 1| 의 최댓값
    int64_t mismatched = 0;       // 같은 층의 텐서들 사이 토큰 수 불일치
    int64_t n_cb = 0;
    std::map<std::string, int64_t> seen; // 이름 접두사별 호출 수
};

static int parse_layer(const char * name, const char * prefix) {
    const size_t n = strlen(prefix);
    if (strncmp(name, prefix, n) != 0) return -1;
    const char * p = name + n;
    if (*p == '\0') return -1;
    for (const char * q = p; *q; ++q) if (*q < '0' || *q > '9') return -1;
    return atoi(p);
}

static const char * P_ARGSORT  = "ffn_moe_argsort-";
static const char * P_WEIGHTS  = "ffn_moe_weights_norm-";
static const char * P_WEIGHTED = "ffn_moe_weighted-";

static const uint8_t * fetch(ms_state & st, const ggml_tensor * t) {
    const size_t nb = ggml_nbytes(t);
    if (t->buffer && ggml_backend_buffer_is_host(t->buffer)) {
        return (const uint8_t *) t->data;
    }
    st.buf.resize(nb);
    ggml_backend_tensor_get(t, st.buf.data(), 0, nb);
    return st.buf.data();
}

static bool ms_cb(struct ggml_tensor * t, bool ask, void * user_data) {
    auto & st = *(ms_state *) user_data;
    const char * name = t->name;
    int il;
    if (ask) {
        return parse_layer(name, P_ARGSORT) >= 0 || parse_layer(name, P_WEIGHTS) >= 0 || parse_layer(name, P_WEIGHTED) >= 0;
    }
    st.n_cb++;
    if (st.acc == nullptr) return true;
    acc_t & A = *st.acc;
    const int h = st.half;

    if ((il = parse_layer(name, P_ARGSORT)) >= 0) {
        st.seen["argsort"]++;
        if (il >= st.n_layer) { st.seen["argsort_out_of_range_layer"]++; return true; }
        GGML_ASSERT(t->type == GGML_TYPE_I32);
        GGML_ASSERT(t->ne[0] == st.n_expert);
        const int64_t ntok = t->ne[1] * t->ne[2] * t->ne[3];
        const uint8_t * d = fetch(st, t);
        auto & ids = st.ids[il];
        ids.resize(ntok * st.n_used);
        for (int64_t i = 0; i < ntok; ++i) {
            const int32_t * row = (const int32_t *) (d + i * t->nb[1]);
            for (int k = 0; k < st.n_used; ++k) {
                const int32_t e = row[k];
                ids[i * st.n_used + k] = e;
                if (e < 0 || e >= st.n_expert) { st.bad_ids++; continue; }
                for (int k2 = 0; k2 < k; ++k2) if (row[k2] == e) st.bad_ids++;
                A.count[A.idx(h, il, e)] += 1.0;
            }
        }
        A.tokens_layer[(size_t) h * A.L + il] += (double) ntok;
        st.ids_ntok[il] = ntok;
        return true;
    }
    if ((il = parse_layer(name, P_WEIGHTS)) >= 0) {
        st.seen["weights_norm"]++;
        if (il >= st.n_layer) return true;
        GGML_ASSERT(t->type == GGML_TYPE_F32);
        GGML_ASSERT(ggml_is_contiguous(t));
        GGML_ASSERT(t->ne[0] == st.n_used);
        const int64_t ntok = ggml_nelements(t) / st.n_used;
        if (ntok != st.ids_ntok[il]) { st.mismatched++; return true; }
        const float * w = (const float *) fetch(st, t);
        auto & wts = st.wts[il];
        wts.assign(w, w + ntok * st.n_used);
        const auto & ids = st.ids[il];
        for (int64_t i = 0; i < ntok; ++i) {
            double s = 0.0;
            for (int k = 0; k < st.n_used; ++k) {
                const int32_t e = ids[i * st.n_used + k];
                const float wk = w[i * st.n_used + k];
                s += wk;
                if (e >= 0 && e < st.n_expert) A.wsum[A.idx(h, il, e)] += wk;
            }
            st.max_wsum_dev = std::max(st.max_wsum_dev, std::fabs(s - 1.0));
        }
        st.wts_ntok[il] = ntok;
        return true;
    }
    if ((il = parse_layer(name, P_WEIGHTED)) >= 0) {
        st.seen["weighted"]++;
        if (il >= st.n_layer) return true;
        GGML_ASSERT(t->type == GGML_TYPE_F32);
        GGML_ASSERT(ggml_is_contiguous(t));
        GGML_ASSERT(t->ne[1] == st.n_used);
        const int64_t n_embd = t->ne[0];
        const int64_t ntok = t->ne[2] * t->ne[3];
        if (ntok != st.ids_ntok[il] || ntok != st.wts_ntok[il]) { st.mismatched++; return true; }
        const float * y = (const float *) fetch(st, t);
        const auto & ids = st.ids[il];
        const auto & wts = st.wts[il];
        for (int64_t i = 0; i < ntok; ++i) {
            for (int k = 0; k < st.n_used; ++k) {
                const float * v = y + (i * st.n_used + k) * n_embd;
                double ss = 0.0;
                for (int64_t j = 0; j < n_embd; ++j) ss += (double) v[j] * v[j];
                const double nrm = std::sqrt(ss);
                const int32_t e = ids[i * st.n_used + k];
                if (e < 0 || e >= st.n_expert) continue;
                A.reap[A.idx(h, il, e)] += nrm;
                const float wk = wts[i * st.n_used + k];
                if (wk > 0.0f) A.ean[A.idx(h, il, e)] += nrm / wk;
            }
        }
        return true;
    }
    return true;
}

static std::string read_file(const std::string & path) {
    std::ifstream f(path, std::ios::binary);
    if (!f) throw std::runtime_error("cannot open " + path);
    std::stringstream ss; ss << f.rdbuf();
    return ss.str();
}

int main(int argc, char ** argv) {
    std::setlocale(LC_NUMERIC, "C");

    std::vector<ms_input> inputs;
    std::string out_path;
    int64_t max_tokens = 0;
    int chunk = 2048;

    // 이 도구의 인자(--ms-*)를 빼고 나머지를 llama.cpp 공통 인자 해석기에 넘긴다
    std::vector<char *> rest;
    rest.push_back(argv[0]);
    for (int i = 1; i < argc; ++i) {
        std::string a = argv[i];
        auto need = [&](void) -> std::string {
            if (i + 1 >= argc) { fprintf(stderr, "missing value for %s\n", a.c_str()); exit(1); }
            return argv[++i];
        };
        if (a == "--ms-input") {
            std::string v = need();
            size_t p1 = v.find(':'), p2 = v.find(':', p1 + 1);
            if (p1 == std::string::npos || p2 == std::string::npos) { fprintf(stderr, "bad --ms-input %s\n", v.c_str()); return 1; }
            ms_input in{v.substr(0, p1), v.substr(p1 + 1, p2 - p1 - 1), v.substr(p2 + 1)};
            if (in.format != "txt" && in.format != "jsonl" && in.format != "ids") { fprintf(stderr, "format must be txt, jsonl or ids\n"); return 1; }
            inputs.push_back(in);
        } else if (a == "--ms-out") {
            out_path = need();
        } else if (a == "--ms-max-tokens") {
            max_tokens = std::stoll(need());
        } else if (a == "--ms-chunk") {
            chunk = std::stoi(need());
        } else {
            rest.push_back(argv[i]);
        }
    }
    if (inputs.empty() || out_path.empty()) {
        fprintf(stderr, "usage: %s --ms-input LABEL:txt|jsonl:PATH ... --ms-out OUT.json [--ms-max-tokens N] [--ms-chunk N] -m MODEL [llama args]\n", argv[0]);
        return 1;
    }

    common_params params;
    common_init();
    if (!common_params_parse((int) rest.size(), rest.data(), params, LLAMA_EXAMPLE_COMMON)) {
        return 1;
    }
    if (params.n_ctx < chunk) { fprintf(stderr, "-c (%d) must be >= --ms-chunk (%d)\n", params.n_ctx, chunk); return 1; }

    llama_backend_init();
    llama_numa_init(params.numa);

    ms_state st;
    params.cb_eval = ms_cb;
    params.cb_eval_user_data = &st;
    params.warmup = false;

    auto llama_init = common_init_from_params(params);
    auto * model = llama_init->model();
    auto * ctx   = llama_init->context();
    if (model == nullptr || ctx == nullptr) { LOG_ERR("failed to init\n"); return 1; }

    const llama_vocab * vocab = llama_model_get_vocab(model);
    const bool add_bos = llama_vocab_get_add_bos(vocab);

    // 구조 값은 GGUF 메타데이터에서 읽는다
    auto meta_i = [&](const char * key) -> int {
        char b[256];
        if (llama_model_meta_val_str(model, key, b, sizeof(b)) < 0) return -1;
        return atoi(b);
    };
    char arch[64] = {0};
    llama_model_meta_val_str(model, "general.architecture", arch, sizeof(arch));
    const std::string a = arch;
    st.n_expert = meta_i((a + ".expert_count").c_str());
    st.n_used   = meta_i((a + ".expert_used_count").c_str());
    const int block_count = meta_i((a + ".block_count").c_str());
    const int nextn = std::max(0, meta_i((a + ".nextn_predict_layers").c_str()));
    st.n_layer = block_count - nextn;
    LOG_INF("moe-stats: arch=%s block_count=%d nextn=%d -> n_layer=%d n_expert=%d n_used=%d add_bos=%d\n",
            arch, block_count, nextn, st.n_layer, st.n_expert, st.n_used, add_bos);
    if (st.n_expert <= 0 || st.n_used <= 0 || st.n_layer <= 0) { LOG_ERR("not a MoE model\n"); return 1; }
    st.ids.resize(st.n_layer); st.wts.resize(st.n_layer);
    st.ids_ntok.assign(st.n_layer, -1); st.wts_ntok.assign(st.n_layer, -1);

    const int n_batch = params.n_batch;
    common_batch batch(ctx);

    json out;
    out["tool"] = "llama-moe-stats";
    out["model"] = params.model.path;
    out["shards"] = params.model.shards;
    out["arch"] = a;
    out["n_layer"] = st.n_layer;
    out["n_expert"] = st.n_expert;
    out["n_expert_used"] = st.n_used;
    out["chunk"] = chunk;
    out["n_ctx"] = params.n_ctx;
    out["n_batch"] = n_batch;
    out["n_ubatch"] = params.n_ubatch;
    out["max_tokens_per_input"] = max_tokens;
    out["add_bos"] = add_bos;
    out["groups"] = json::array();

    const auto t_all0 = std::chrono::steady_clock::now();

    for (const auto & in : inputs) {
        // 시퀀스 목록 만들기
        std::vector<std::vector<llama_token>> seqs;
        std::vector<std::string> seq_ids;
        int64_t n_src_tokens = 0;
        if (in.format == "txt") {
            const std::string text = read_file(in.path);
            std::vector<llama_token> toks = common_tokenize(ctx, text, false, false);
            n_src_tokens = (int64_t) toks.size();
            const int64_t n_chunks_max = (int64_t) toks.size() / chunk;
            int64_t n_chunks = n_chunks_max;
            if (max_tokens > 0) n_chunks = std::min<int64_t>(n_chunks, max_tokens / chunk);
            for (int64_t c = 0; c < n_chunks; ++c) {
                std::vector<llama_token> s(toks.begin() + c * chunk, toks.begin() + (c + 1) * chunk);
                if (add_bos) s[0] = llama_vocab_bos(vocab);
                seqs.push_back(std::move(s));
                seq_ids.push_back("tok[" + std::to_string(c * chunk) + ":" + std::to_string((c + 1) * chunk) + ")");
            }
        } else if (in.format == "ids") {
            std::ifstream f(in.path);
            if (!f) { LOG_ERR("cannot open %s\n", in.path.c_str()); return 1; }
            std::string line;
            int64_t total = 0, ln = 0;
            const int32_t n_vocab = llama_vocab_n_tokens(vocab);
            while (std::getline(f, line)) {
                ++ln;
                if (line.empty()) continue;
                json j = json::parse(line);
                std::vector<llama_token> s = j.at("ids").get<std::vector<llama_token>>();
                for (llama_token t : s) { if (t < 0 || t >= n_vocab) { LOG_ERR("bad token id %d (line %lld)\n", t, (long long) ln); return 1; } }
                std::string id = j.contains("id") ? (j["id"].is_string() ? j["id"].get<std::string>() : j["id"].dump()) : ("line" + std::to_string(ln));
                n_src_tokens += (int64_t) s.size();
                if ((int) s.size() > chunk) s.resize(chunk);
                if (s.empty()) continue;
                if (add_bos) s[0] = llama_vocab_bos(vocab);
                if (max_tokens > 0 && total + (int64_t) s.size() > max_tokens) break;
                total += (int64_t) s.size();
                seqs.push_back(std::move(s));
                seq_ids.push_back(id);
            }
        } else {
            std::ifstream f(in.path);
            if (!f) { LOG_ERR("cannot open %s\n", in.path.c_str()); return 1; }
            std::string line;
            int64_t total = 0, ln = 0;
            while (std::getline(f, line)) {
                ++ln;
                if (line.empty()) continue;
                json j = json::parse(line);
                std::string text = j.at("text").get<std::string>();
                std::string id = j.contains("id") ? (j["id"].is_string() ? j["id"].get<std::string>() : j["id"].dump()) : ("line" + std::to_string(ln));
                std::vector<llama_token> s = common_tokenize(ctx, text, true, true);
                n_src_tokens += (int64_t) s.size();
                if ((int) s.size() > chunk) s.resize(chunk);
                if (s.empty()) continue;
                if (max_tokens > 0 && total + (int64_t) s.size() > max_tokens) break;
                total += (int64_t) s.size();
                seqs.push_back(std::move(s));
                seq_ids.push_back(id);
            }
        }

        acc_t acc;
        acc.init(st.n_layer, st.n_expert);
        st.acc = &acc;
        int64_t n_tok = 0, n_tok_half[2] = {0, 0};
        const auto t0 = std::chrono::steady_clock::now();
        LOG_INF("moe-stats: group %s (%s) %zu sequences\n", in.label.c_str(), in.path.c_str(), seqs.size());

        for (size_t si = 0; si < seqs.size(); ++si) {
            st.half = (int) (si % 2);
            llama_memory_clear(llama_get_memory(ctx), true);
            const auto & s = seqs[si];
            for (size_t b0 = 0; b0 < s.size(); b0 += n_batch) {
                const size_t b1 = std::min(s.size(), b0 + (size_t) n_batch);
                batch.clear();
                for (size_t k = b0; k < b1; ++k) {
                    batch.add(s[k], (llama_pos) k, 0, true);
                }
                if (llama_process(ctx, LLAMA_PROCESS_TYPE_DECODE, batch.get())) {
                    LOG_ERR("decode failed (group %s seq %zu)\n", in.label.c_str(), si);
                    return 1;
                }
            }
            n_tok += (int64_t) s.size();
            n_tok_half[st.half] += (int64_t) s.size();
            if ((si + 1) % 20 == 0 || si + 1 == seqs.size()) {
                const double el = std::chrono::duration<double>(std::chrono::steady_clock::now() - t0).count();
                LOG_INF("moe-stats: %s %zu/%zu seq, %lld tok, %.1f s, %.0f tok/s\n", in.label.c_str(), si + 1, seqs.size(),
                        (long long) n_tok, el, n_tok / std::max(el, 1e-9));
            }
        }
        llama_synchronize(ctx);
        const double secs = std::chrono::duration<double>(std::chrono::steady_clock::now() - t0).count();
        st.acc = nullptr;

        json g;
        g["label"] = in.label;
        g["format"] = in.format;
        g["path"] = in.path;
        g["source_tokens"] = n_src_tokens;
        g["n_sequences"] = seqs.size();
        g["n_tokens"] = n_tok;
        g["n_tokens_half"] = {n_tok_half[0], n_tok_half[1]};
        g["seconds"] = secs;
        g["sequence_ids"] = seq_ids;
        json layers = json::array();
        for (int il = 0; il < st.n_layer; ++il) {
            json lj;
            lj["layer"] = il;
            for (int h = 0; h < 2; ++h) {
                std::vector<double> c(st.n_expert), w(st.n_expert), r(st.n_expert), e(st.n_expert);
                for (int x = 0; x < st.n_expert; ++x) {
                    c[x] = acc.count[acc.idx(h, il, x)]; w[x] = acc.wsum[acc.idx(h, il, x)];
                    r[x] = acc.reap[acc.idx(h, il, x)];  e[x] = acc.ean[acc.idx(h, il, x)];
                }
                json hj;
                hj["tokens"] = acc.tokens_layer[(size_t) h * st.n_layer + il];
                hj["count"] = c; hj["weight_sum"] = w; hj["reap_sum"] = r; hj["out_norm_sum"] = e;
                lj[h == 0 ? "half0" : "half1"] = hj;
            }
            layers.push_back(lj);
        }
        g["layers"] = layers;
        out["groups"].push_back(g);
        LOG_INF("moe-stats: group %s done: %lld tokens in %.1f s\n", in.label.c_str(), (long long) n_tok, secs);
    }

    out["seconds_total"] = std::chrono::duration<double>(std::chrono::steady_clock::now() - t_all0).count();
    out["checks"] = {
        {"bad_ids", st.bad_ids},
        {"max_abs_weight_sum_minus_1", st.max_wsum_dev},
        {"mismatched_token_counts", st.mismatched},
        {"callbacks", st.n_cb},
        {"seen", st.seen},
    };
    std::ofstream of(out_path);
    of << out.dump() << "\n";
    of.close();
    LOG_INF("moe-stats: wrote %s (bad_ids=%lld max|wsum-1|=%.3g mismatched=%lld)\n", out_path.c_str(),
            (long long) st.bad_ids, st.max_wsum_dev, (long long) st.mismatched);

    llama_backend_free();
    return 0;
}
