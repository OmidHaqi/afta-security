# AFTA Security Skill

A portable multi-profile skill for secure software development, evidence-based security reviews, and threat modeling. The original AFTA v1.9 checklist remains intact.

Supports **Claude Code, GitHub Copilot, Cursor, and Codex**. Includes **79 main requirements** and **307 detail and option rows** across 15 categories. Package version: **2.0.0** (AFTA catalog baseline retained at 1.1.0).

## Security profiles

| Profile | Baseline | Purpose |
|---|---|---|
| AFTA | 1.9 | Original 79 requirements and 307 detail rows |
| OWASP Web | Top 10:2025 | Web risk screening |
| OWASP ASVS | 5.0.0 | 345 verification controls, cumulative levels 1–3 |
| OWASP LLM | Top 10:2026 | Model application security risks |
| OWASP Agentic | Top 10:2026 | Agents, tools and delegated actions |
| Threat modeling | STRIDE / OWASP guidance | Architecture, trust boundaries, Mermaid DFD and risk register |

The three Top 10 profiles contain original screening questions mapped to their versioned risk IDs, not the full original documents. The ASVS source CSV is packaged unchanged under its own CC BY-SA 4.0 license. See [sources and licensing](afta-security/references/owasp/sources.md). Profiles are selected by system scope and tracked independently.

## Installation

Clone this repository, then run the installer from its root directory:

```bash
git clone https://github.com/OmidHaqi/afta-security.git
cd afta-security
```

Bash:

```bash
bash ./install.sh --agent all --scope user
```

Windows PowerShell:

```powershell
powershell -NoProfile -ExecutionPolicy Bypass -File .\install.ps1 -Agent all -Scope user
```

See [INSTALL.md](INSTALL.md) for project installation, individual agents, previews, and updates with backups.

## Usage

Ask your agent:

```text
Use the afta-security skill to review this project against the AFTA v1.9 checklist.
For each requirement, report evidence, status, gaps, and the next action.
Mark anything requiring runtime testing or a security owner's interpretation as needs_review.
```

The workflow and resources are defined in [SKILL.md](afta-security/SKILL.md). The optional report helper requires Python 3.9 or later. Installing the skill and using its instructions do not require Python.

### Multi-profile review

```text
Use afta-security for a security architecture review.
Identify relevant profiles and explain scope; produce a Mermaid data-flow diagram
and STRIDE threat register. Assess OWASP web/API, LLM and agentic risks where applicable,
and consolidate findings without duplicating root causes. Mark missing evidence needs_review.
```

For machine-readable reporting, copy the existing project-profile template, fill project facts, and select profiles:

```bash
python3 afta-security/scripts/security.py list
python3 afta-security/scripts/security.py init --profile project-profile.json --profiles afta owasp-web owasp-asvs owasp-llm owasp-agentic threat-modeling --asvs-level 2 --out security-report.json
python3 afta-security/scripts/security.py validate security-report.json
python3 afta-security/scripts/security.py render security-report.json --out security-report.md
```

Select only relevant profiles; the example is not a mandate to assess all. See [profile selection](afta-security/references/profiles.md), [threat modeling](afta-security/references/threat-modeling.md), and the [unified report template](afta-security/assets/unified-report-template.md). The helper requires Python 3.9+ and initializes pending assessments; it does not scan software or independently verify evidence.

## Language and source

The documentation, workflow, and report template are in English. Original requirement text and selection options remain in Persian to preserve traceability to the supplied document. The optional report helper currently produces Persian report text; agents can write English reports using the English template.

General requirements were extracted from a populated document; previous product answers and selections were excluded. The original Word document and company project data are not included. The source's authenticity and current official status have not been independently verified. See [source notes](afta-security/references/source-notes.md) for provenance, the source fingerprint, and unresolved ambiguities.

This skill provides engineering assistance, not certification or a guarantee of security.

## Validation

For this update, run `python3 -m unittest discover -s tests -v` from the repository root. Tests cover legacy catalog integrity, profile selection, cumulative ASVS levels, finding references, report validation and no-overwrite behavior. Bash installation and identical reinstall were checked on Linux. PowerShell and end-to-end behavior in all four AI agents have not been retested for this update.
