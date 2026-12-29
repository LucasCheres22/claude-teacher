# Security Policy

## Reporting a vulnerability

Please do not open a public issue for security problems.

Report vulnerabilities privately through GitHub's **private vulnerability reporting** on this repository:

1. Go to the **Security** tab of the repository.
2. Click **Report a vulnerability**.
3. Describe the problem, the steps to reproduce it, and the affected version.

Reports are handled privately until a fix is available. The maintainers will reply as soon as they can and will credit the reporter in the release notes if you wish.

## Supported versions

| Version | Supported |
|---------|-----------|
| 0.1.0   | Yes (current) |
| Earlier development commits | No |

## How the tool handles your files

claude-teacher reads only the files you pass on the command line and writes Markdown to the output folder you choose. It does not send your files, their content, or derived output to any server by default.

The one network access is indirect: on first use, `tiktoken` may download its tokenizer data. If that download is not possible, the tool falls back to a word-based estimate and says so in the generated index. Optional converters installed with the `office` extra are used only when you run a conversion that needs them.

Still, treat the generated output as you would treat the source: if the source is private, the output is private too.
