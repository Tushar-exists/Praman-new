# Security

Found a hole? Please don't open a public issue. Use **Security → Report a vulnerability** on this repo's GitHub page. Fixes go into the newest version only.

What Praman protects, and where the test is:

- Only the hash of a key is stored, and no key sees another's documents: `tests/test_api.py`.
- Text in a document is data. Passages that give orders to an AI are held back, but [not all of them are found](README.md#results): `tests/test_safety.py`.
- Limits on uploads, questions and test runs. PDFs are read in a process of their own, with a time limit: `tests/test_operations.py`.
- Praman itself doesn't encrypt the connection or the disk. Put HTTPS in front, and use an encrypted disk for private documents.
