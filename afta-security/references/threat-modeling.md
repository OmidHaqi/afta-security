# Threat modeling (STRIDE)

Use the OWASP [Threat Modeling Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Threat_Modeling_Cheat_Sheet.html) and [Threat Modeling Project](https://owasp.org/projects/threat-modeling-project/) as methodological references. STRIDE is a classification aid, not a certification checklist. Reassess whenever boundaries, permissions, integrations, data flows or deployment change.

## Procedure

1. **Scope and evidence:** establish revision, environment, assumptions, external actors, assets, processes, data stores, entry points and privileges. Ground architecture in files or documented facts. Label unverified or proposed elements on the diagram; never invent deployment facts.
2. **Data-flow diagram:** draw an actual system diagram in Mermaid. Use nodes for external actors, processes and stores, labeled directed edges for data/commands, and subgraphs for distinct trust domains. Give flows stable IDs (F01, F02). Inventory protocol, data sensitivity, authentication, authorization, intended recipients and boundary crossing for each flow; mark unknowns.
3. **Threat discovery:** consider each asset, component, flow and crossing using STRIDE. Use stable IDs (TM-001, etc.) and document cause, preconditions, impact, affected asset/flow, evidence and plausible misuse. List categories/flows checked even when no relevant threat is found.
4. **Risk and mitigation:** assess likelihood and impact separately (low/medium/high/critical or a defined project scale); document rationale, existing controls, proposed mitigation, owner, verification method, residual risk and decision. Risk acceptance requires an authorized owner's recorded decision, never AI assumption.
5. **Validate and iterate:** reconcile diagram and threat inventory, link each risk to related control IDs where evidence supports the mapping, add a regression test or human review task. Static analysis cannot establish runtime effectiveness. Record unresolved risks and assumptions; retain previous assessment.

| Category | Questions to ask |
|---|---|
| S — Spoofing | Can an identity, service, tool, scheduler or event source be impersonated? |
| T — Tampering | Can input, workflow, approval, tool descriptor, memory, or audit data be altered? |
| R — Repudiation | Can operations be performed without reliable attribution or audit evidence? |
| I — Information disclosure | Can secrets, prompts, files, logs or tool results cross unauthorized boundaries? |
| D — Denial of service | Can work queues, resource budgets, model calls, or integrations be exhausted? |
| E — Elevation of privilege | Can a caller exceed its authorization through tools, delegation or execution context? |

For model/tool systems explicitly model external content as untrusted, tool/schema verification, least-privilege delegated identity, approval scope tied to exact parameters, execution isolation, memory integrity, output validation, exfiltration boundaries, retry limits and audit integrity. Check fail-closed behavior and safe cancellation. Treat workflows with no model call as still security-sensitive. Separate architecture-level potential risks from observed implementation defects.

## Example layout only (replace with actual evidence)

```mermaid
flowchart LR
  subgraph U["User trust domain"]
    A["User"]
  end
  subgraph P["Application trust domain"]
    B["Policy enforcement"]
    C["Execution service"]
    D[("Audit store")]
  end
  subgraph X["External trust domain"]
    E["Tool provider"]
  end
  A -->|"F01: Request"| B
  B -->|"F02: Authorized operation"| C
  C -->|"F03: Scoped tool call"| E
  E -->|"F04: Untrusted result"| C
  C -->|"F05: Redacted event"| D
```

Use [../assets/threat-model-template.md](../assets/threat-model-template.md) for deliverables; include full flow and risk inventory, not merely a diagram.
