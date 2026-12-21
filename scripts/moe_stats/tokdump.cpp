// llama-tokdump: llama-moe-stats(scripts/moe_stats/moe_stats.cpp)와 같은 방식으로 보정 글을 토큰화해 내보낸다 (2026-12-21).
// 논문 재표집(PAPER_PROTOCOL.md 3장 R1~R3)의 수집 단위와 토큰 수를 정하는 데만 쓴다. 모델 가중치는 읽지 않는다(vocab_only).
//
//   llama-tokdump <model.gguf> txt   <입력.txt>   <출력.bin>     파일 전체를 common_tokenize(vocab, text, false, false)
//                                                                → int32 리틀엔디언 토큰 열
//   llama-tokdump <model.gguf> jsonl <입력.jsonl> <출력.jsonl>   줄마다 common_tokenize(vocab, text, true, true)
//                                                                → {"line": 줄 번호(1부터), "id": ..., "n_tok": 자르기 전 토큰 수}
// moe_stats.cpp 와 같은 점: 파일 읽기(binary), 토큰화 인자, 빈 줄 건너뛰기, id 규칙(문자열이면 그대로, 아니면 dump, 없으면 line<n>).
#include "common.h"
#include "llama.h"

#include <nlohmann/json.hpp>

#include <cstdio>
#include <fstream>
#include <sstream>
#include <string>
#include <vector>

using json = nlohmann::ordered_json;

static std::string read_file(const std::string & path) {
    std::ifstream f(path, std::ios::binary);
    if (!f) throw std::runtime_error("cannot open " + path);
    std::stringstream ss; ss << f.rdbuf();
    return ss.str();
}

int main(int argc, char ** argv) {
    if (argc != 5) { fprintf(stderr, "usage: %s MODEL txt|jsonl IN OUT\n", argv[0]); return 1; }
    const std::string mpath = argv[1], mode = argv[2], in = argv[3], out = argv[4];
    llama_backend_init();
    auto mp = llama_model_default_params();
    mp.vocab_only = true;
    llama_model * model = llama_model_load_from_file(mpath.c_str(), mp);
    if (!model) { fprintf(stderr, "cannot load %s\n", mpath.c_str()); return 1; }
    const llama_vocab * vocab = llama_model_get_vocab(model);
    fprintf(stderr, "add_bos=%d\n", (int) llama_vocab_get_add_bos(vocab));
    if (mode == "txt") {
        const std::string text = read_file(in);
        std::vector<llama_token> toks = common_tokenize(vocab, text, false, false);
        std::ofstream f(out, std::ios::binary);
        f.write(reinterpret_cast<const char *>(toks.data()), (std::streamsize) (toks.size() * sizeof(llama_token)));
        printf("%zu\n", toks.size());
    } else if (mode == "jsonl") {
        std::ifstream f(in);
        if (!f) { fprintf(stderr, "cannot open %s\n", in.c_str()); return 1; }
        std::ofstream o(out);
        std::string line;
        int64_t ln = 0, n = 0, tot = 0;
        while (std::getline(f, line)) {
            ++ln;
            if (line.empty()) continue;
            json j = json::parse(line);
            std::string text = j.at("text").get<std::string>();
            std::string id = j.contains("id") ? (j["id"].is_string() ? j["id"].get<std::string>() : j["id"].dump()) : ("line" + std::to_string(ln));
            std::vector<llama_token> s = common_tokenize(vocab, text, true, true);
            json r; r["line"] = ln; r["id"] = id; r["n_tok"] = s.size();
            o << r.dump() << "\n";
            ++n; tot += (int64_t) s.size();
        }
        printf("%lld %lld\n", (long long) n, (long long) tot);
    } else {
        fprintf(stderr, "mode must be txt or jsonl\n"); return 1;
    }
    llama_model_free(model);
    llama_backend_free();
    return 0;
}
