# GGUF header check

Run from this directory:

```
python3 -B -m gguf_header_check.cli [--hex] FILE
```

`--hex` reads a text file of hexadecimal bytes, with comment lines beginning with `#`. The samples are synthetic hex text with tiny made-up tensors, not real models. Exit codes are 0 for no findings, 1 for findings, and 2 for input or command errors.

This checks header consistency only. A clean result does not mean a model is safe or that a given loader will accept it. This is not a malware scanner. The tool was written from the GGUF spec text with no code from ggml, llama.cpp, Ollama or `gguf-py`. Quantized block sizes are not in the spec text, so those tensors are `size-not-checked`. Version 2 files were not compared field by field with version 3. Big-endian files cannot be told apart reliably. Overlap checks compare adjacent ranges sorted by offset, so a range containing two others can hide an overlap.
