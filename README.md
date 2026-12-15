# Deny Everything

A wordless cartoon rendered entirely in code: a golden retriever sits
upright in the crater of an exploded sofa cushion, stuffing everywhere,
a tuft of it on his head and a speck on his nose, half-lidded eyes
glancing sideways over one dead-straight mouth. He did not do it.
Nobody saw anything. The crooked picture on the wall agrees.

## Run

```sh
python3 -P -s main.py
```

Writes one file, `picture.png` (1600x1200), into the directory named by
the `MAKEFUN_OUTPUT_DIR` environment variable (default `/output`) and
exits 0. Python standard library only, no network, deterministic output:
every run produces byte-identical bytes.

## License

MIT. See `LICENSE`.
