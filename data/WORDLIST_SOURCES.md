# Recommended public word-list source for the final experiments

The included `demo_wordlist.txt` is a small sample list (about 1,600 words) that is enough for the demo puzzles and the benchmark. For the final project, use the **SCOWL (Spell Checker Oriented Word Lists)** collection maintained by Kevin Atkinson.

- Official project information and current release: https://wordlist.aspell.net/
- SCOWL documentation, source notes and copyright terms: https://wordlist.aspell.net/scowl_v1-readme/
- A downloadable release archive is listed on SourceForge: https://sourceforge.net/projects/wordlist/files/SCOWL/2020.12.07/

SCOWL is organized into word-list sizes and categories. Select and document the English variety (for example, US or UK), size level, categories, and any filtering. The SCOWL readme grants permission to use, copy, modify, distribute and sell the lists provided that the stated copyright notice and permission notice are retained in copies and supporting documentation. The collection also contains material from other sources, so preserve the relevant source and credit notices supplied with the release.

## Convert the selected SCOWL text files for this solver

1. Download the SCOWL release from the official project/download page.
2. Extract it and inspect its `final` directory and included README/source notices.
3. Choose the English word-list files and variety/size appropriate for your experiment.
4. Combine the chosen plain-text word files into one file named `data/wordlist.txt`, one word per line. Keep the original source notices in your report/repository.
5. Run `python main.py` and, at the word prompt, type `data/wordlist.txt` (the path of your file).

Do not silently mix US and UK variants or different SCOWL size levels between experiments. Record the exact archive version, selected files, date accessed, filtering, and resulting number of unique words.
