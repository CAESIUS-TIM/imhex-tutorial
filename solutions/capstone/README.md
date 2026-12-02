# Capstone reference answers

- `format.hexpat` parses the CDB-like `format.bin` and exposes `crc_ok`.
- `key.txt` is the accepted input for `labs/build/crackme_capstone`.
- `protocol_parser.py` parses `src/assets/capstone/capture.pcap` and reports the
  malformed sixth frame.

`python3 course-tools/check_capstone.py --submission solutions/capstone` validates
the three tracks. The parser is intentionally small; compare it with your own
implementation rather than copying it before you have tried the labs.
