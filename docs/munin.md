# Experiment 002 local validation

Native Ollama 0.40.26 on an Apple M5 with 32 GiB unified memory. The [machine-readable benchmark results](../benchmarks/international-m5.json) include all four tested manifest digests, repetition shares, challenge scores, loading, prompt processing and decode rates. Benchmarks used the same ten one-turn Island challenges twice per model.

| Model | Accepted | Immediate goals | Mean latency | First content | Output tokens / wall second |
|---|---:|---:|---:|---:|---:|
| Llama 3.2 1B | 20/20 | 5/20 | 658 ms | 60 ms | 67.46 |
| Qwen3 8B | 20/20 | 16/20 | 1,928 ms | 472 ms | 17.37 |
| Ministral 3 8B | 20/20 | 11/20 | 2,905 ms | 525 ms | 17.66 |
| Munin Ministral 8B | 20/20 | 13/20 | 1,970 ms | 536 ms | 16.11 |
| GPT-OSS 20B | Unmeasured | Unmeasured | — | — | — |

These are individual runs with different loading conditions. The number of probes per cognitive dimension is small. All four missed both negotiation goals. Passing syntax and engine validation alone does not establish competence. The samples cannot determine general superiority or attribute differences to developer location. The [scheduling notes](scheduling.md) include earlier measurements and caveats about memory sampling.

The four Ollama library manifests matched the [pinned registry](../manager/registry.py). GPT-OSS was downloaded without loading it. Its 13.79 GB manifest led to a 20.06 GiB cold-start requirement including headroom. Only 12.65 GiB were available at the attempted benchmark. The five-model gate remains closed.

## Munin provenance

The [official Apache-2.0 release](https://huggingface.co/danish-foundation-models/munin-ministral3-8B/tree/d7f8d5308dc2cf3a1f3585140fde90a90b372676) is a Danish post-training of Ministral-3-8B-Base-2512. The comparison model is the French Instruct derivative. Differences can reflect both post-training and packaging. No official Ollama tag or compatible pre-quantized build was verified in the search.

The four Safetensors shards were checked against the source revision's published LFS hashes. The downloaded source includes vision weights. The publisher specifies text-only use. Conversion exported 309 language tensors with 34 transformer blocks. Ollama identifies the result as an 8.5B Mistral3 text model.

1. Use an isolated Python 3.12 environment and [llama.cpp revision 4855beff](https://github.com/ggml-org/llama.cpp/tree/4855beff56b2e741b77ff71b808f42189af8df03). Install its conversion requirements. Build the llama-quantize and llama-tokenize targets with Metal disabled for the conversion tools. Native Ollama handles inference separately.
2. Stage a copy of the verified model directory. In the staged config only, remove the nested text_config.architectures array naming MistralForCausalLM. This lets the converter select the published top-level Mistral3ForConditionalGeneration class. Preserve the ministral3 text type, YaRN parameters and 0.1 attention temperature scale. The converter fell back to reading config.json because the pinned Transformers library could not resolve the nested type.
3. Run convert_hf_to_gguf.py with the staged directory, model name munin-ministral3-8B and BF16 output. Keep the publisher's tokenizer.json, chat_template.jinja and all ten added special tokens. The base Tekken file alone is insufficient. In the generated GGUF set the boolean tokenizer.ggml.add_bos_token to false. The publisher's chat-template rendering already controls the prompt boundary. Automatic insertion produced one unwanted leading token.
4. Quantize the BF16 output with llama-quantize using Q4_K_M and three threads. Check both GGUF files against the original tokenizer with thinking disabled, a system message and one user message. Token IDs matched exactly on five examples covering English, Danish, Norwegian, Unicode and action JSON. Confirm the Tekken pre-tokenizer, vocabulary size 131,082, end token 131,073 and no implicit beginning token.
5. Import the result into the local Ollama library through the manager GGUF path. The import included a text-only ChatML template with an empty thinking block. Ollama's model inspection returned the embedded publisher Jinja template. Check the effective template on every runtime version. Never infer fidelity from file size alone.

| Artifact | SHA-256 |
|---|---|
| Q4_K_M GGUF, 5,198,448,736 bytes | `b2e92db7658ba7f23fafc99259ed35e39585dc4920313bda4cd3fe748175f220` |
| Installed munin-ministral3:8b manifest | `44949b0bb88857efd7f3140445da3e16a01324a8cf70db5f38a9457d7a156878` |

The imported model answered the Danish and English capital questions correctly in the respective languages and produced a Danish response to a water-shortage question. A three-adult, two-hour Island trial completed six decisions. Five were accepted and one message was rejected for an invalid recipient. Replay matched all three checkpoints. These checks validate this local path only. Generation quality was not compared to a full-precision reference runtime.

## Live pilots

Each model first ran alone with three adults over two hourly rounds. Llama, Qwen and Ministral each had six accepted actions. Munin had five accepted actions and the invalid recipient described above. All four runs replayed through hour two.

The custom one-day pilots allocated one adult per model, each scheduled every four hours. The two-model pilot used Llama and Qwen. Adding Ministral and then Munin brought the total to three and four models. The engine accepted 12/12, 18/18 and 24/24 actions respectively. All 25 checkpoints matched on replay for each day. The three- and four-model pilots resumed after resource checks stopped execution. These results demonstrate recovery and equal turn counts across sequential model loads. They do not establish simultaneous residency or uninterrupted throughput.

| Four-model pilot | Turns | Mean call latency including loading |
|---|---:|---:|
| Llama | 6 | 1,808 ms |
| Qwen | 6 | 4,756 ms |
| Ministral | 6 | 7,747 ms |
| Munin | 6 | 5,225 ms |

The last successful resume took 110.35 seconds, excluding earlier attempts and waiting. Peak sampled host swap usage was 2,370.31 MiB. Samples can miss model residency during switching. The agents gathered 19 times, moved four times and gave once. With one agent per model, differences can reflect individual starting conditions. The planned five-model day and longer studies still require GPT-OSS qualification.
