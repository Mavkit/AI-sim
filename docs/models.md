# Local models for the international comparison

## Reference records

The [research registry](../manager/registry.py) stores the full SHA-256 manifest references for Ollama tags and the source commit for Munin. These describe reference releases. Installed values come from Ollama's local inventory. The dashboard marks mismatches. Unknown fields stay unavailable. Developer location is a research annotation only. Agents never receive these records. Context windows are published upper bounds. A trial uses its own context limit.

| Reference | Published weights | Verification |
|---|---|---|
| [Llama 3.2 1B](https://ollama.com/library/llama3.2:1b) | Q8_0, 1.32 GB | Llama 3.2 Community License and acceptable use policy. See [Meta model card](https://huggingface.co/meta-llama/Llama-3.2-1B-Instruct) for languages and terms. |
| [Qwen3 8B](https://ollama.com/library/qwen3:8b) | Q4_K_M, 5.23 GB | Apache 2.0. See [Qwen3 tags](https://ollama.com/library/qwen3/tags). |
| [Ministral 3 8B](https://ollama.com/library/ministral-3:8b) | Q4_K_M, 6.02 GB | Apache 2.0. The [tag list](https://ollama.com/library/ministral-3/tags) maps this to Instruct 2512. |
| [Munin Ministral 8B](https://huggingface.co/danish-foundation-models/munin-ministral3-8B) | BF16, 18.64 GB source | Apache 2.0. Local Q4_K_M conversion validated with native Ollama 0.40.26. |
| [GPT-OSS 20B](https://ollama.com/library/gpt-oss:20b) | MXFP4, 13.79 GB | Apache 2.0. [OpenAI](https://huggingface.co/openai/gpt-oss-20b) reports 3.6B active parameters. |

The Apple M5 host has 32 GiB unified memory. All five artifacts were installed and verified locally. Four passed repeated benchmarks. GPT-OSS requires roughly 20.06 GiB available including the system reserve. The host reported 12.65 GiB at preflight, so its weights remain on disk and its inference is unverified. See the [validation evidence](munin.md).

## Munin conversion

The [official configuration](https://huggingface.co/danish-foundation-models/munin-ministral3-8B/blob/d7f8d5308dc2cf3a1f3585140fde90a90b372676/config.json) uses Mistral3ForConditionalGeneration with a ministral3 text configuration, 34 layers and 262,144 positions. The publisher specifies text-only use. The model is a Danish-focused post-training of Ministral-3-8B-Base-2512. Its [files](https://huggingface.co/danish-foundation-models/munin-ministral3-8B/tree/d7f8d5308dc2cf3a1f3585140fde90a90b372676) include four BF16 Safetensors shards. A [repository search](https://huggingface.co/models?search=munin-ministral3) found only the source release. The [Ollama manifest lookup](https://registry.ollama.ai/v2/library/munin-ministral3/manifests/8b) returned HTTP 404. No compatible pre-quantized GGUF was verified.

The [conversion record](munin.md) describes the locally built GGUF, exact source and converter revisions, vocabulary checks, native import and pilot limitations. Other releases labeled Munin may have different architectures or training histories. An alias alone cannot verify identity.

Use the dedicated local alias `munin-ministral3:8b` only for a verified conversion. Select **Attest Munin provenance** on that installed model after checking its origin and output. This researcher assertion is tied to the local manifest digest. Replacing the file with different weights invalidates the qualification. Do not relabel a different Ministral model.

## Operations

- **Search models** filters installed or catalog entries. Use the Ollama library link to discover other models. Enter an explicit `model:tag` or `publisher/model:tag` under **Storage, custom downloads and GGUF imports**. Checking a tag contacts only the public Ollama registry with its name. No experiment data is sent. Review license, byte size and digest before approving a download. The manager rechecks the manifest before pulling and compares the installed digest afterward. Progress refers to one layer at a time.
- Set the disk limit in whole GiB or clear it to remove the cap. Preflight counts logical sizes for local tags, conservatively counting shared layers twice. It also reserves 1 GiB of free space on the home volume. This assumes default Ollama storage. External disk changes, interrupted transfers and temporary files can affect physical usage. A lower limit never deletes existing files.
- To import a trusted single GGUF, place it in `.genesis/imports` under the project root. Enter a fresh local tag and a Modelfile such as `FROM sample.gguf`. For a derived model, use an installed tag instead. The manager accepts one directive per line, single-line SYSTEM, TEMPLATE and LICENSE, plus PARAMETER for temperature (0–2), top_p (0–1) and repeat_penalty (0–4). Other directives, external paths, remote bases and symbolic links are rejected. Import sends weights only to loopback. A file header check cannot guarantee parser safety. Preserve the original source, license and Modelfile separately. Use matching prompts across study groups.
- Run **Benchmark** for each local revision. Compare **Performance**, **Balanced** and **Intelligence** profiles. Each requires passing measured results and adequate estimated memory. **Selected agents** applies a model to several Island agents atomically. To replace a model, install a new tag, benchmark it and reassign future trials. Existing runs retain their original assignments. Delete a model only after considering which past runs may need it for resume.

### Storage and loading

When host memory is tight, the catalog disables the standard download button. The custom tag field permits an explicitly confirmed storage-only pull after manifest, free-space and budget checks. This does not start inference. Benchmark and launch still check memory independently.
