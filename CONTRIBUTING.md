# How a change gets in

1. **Plan.** Say what will change and how you will know that it works. The plan and the rules of the product are in [CLAUDE.md](CLAUDE.md).
2. **Branch.** One branch for one change, from `main`. Nobody commits to `main` itself.
3. **Build,** with a test. A fixed bug gets a test that fails without the fix.
4. **Check** on your computer:
   ```bash
   uv run ruff check . && uv run ruff format --check . && npx pyright
   uv run python -m pytest
   npm --prefix web run build && npm --prefix web test
   ```
   If you touched the search or the models, also `uv run python -m evals.check`.
5. **Pull request.** These checks run on it:

   | Workflow | What it proves | When |
   |---|---|---|
   | Check | Style, types, tests, 90% coverage. The site in a real browser on two screen sizes, with accessibility. The real container starts and answers. No secrets in the history | Every pull request, and `main` |
   | Quality | The real models still answer the sample as well as before | When the engine changes, and weekly |
   | Security | No known holes in the packages. CodeQL reads the code for mistakes that open a hole | Every pull request, and weekly |

6. **Release.** If the search or the models changed, first run Actions, Exam: the last release and the new version answer the same questions. The rule for passing is in `evals/exam.py`. Then raise `__version__` in `praman/__init__.py`, merge, then tag it: `git tag v0.2.0 && git push origin v0.2.0`. All checks run again. Then the image that was tested is pushed to GitHub's registry, and a release page is written.

This is continuous delivery, not deployment: every tag gives an image that is ready to run, and a person decides when a server takes it. [Running a server](docs/SERVER.md) says how to update and go back.

**Changing the tables:** add a step at the end of `STEPS` in `praman/store/db.py`. Only add tables and columns, so that the version before still runs on the file.
