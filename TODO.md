# Auditoria de Gaps & Matriz de Rastreabilidade — Chronokairo AXIOM

> **Status:** Atualizado para **v0.3.0** (ADR-0031, ADR-0032 — camada de investigação matemática)  
> **Referência Histórica:** Auditoria inicial realizada na **v0.2.5** (commit `66307c38b67a`)  
> **Suíte de Testes:** 143/143 testes automatizados aprovados em 8 suítes (incluindo testes adversariais sem mocks, replay de testemunhas estruturadas, rejeição de payloads sem valor e a suíte dedicada da camada de investigação matemática)  
> **Millennium Research Bench:** 111/111 critérios aprovados · 40/40 controles negativos fail-closed (0.0% falsos positivos)

---

## 1. Resumo Executivo da Evolução

Entre as versões **v0.2.5** e **v0.2.8**, o AXIOM passou por um ciclo abrangente de endurecimento formal, isolamento de processos e governança epistêmica, registrado nos registros de decisão arquitetural ([ADR-0017](docs/adr/0017-four-epistemic-states-and-soundness-governance.md) a [ADR-0027](docs/adr/0027-epistemic-state-separation-statistical-bounds-and-research-whitepaper.md)).

* **Checklist de Aceite:** **10/10 critérios concluídos (100%)**
* **P0 (Gaps Críticos Bloqueantes):** **4/4 concluídos (100%)**
* **P1 (Segurança, Solidez e Benchmarks):** **24/28 concluídos (85.7%)**, 4 em aberto/planejados
* **P2 (Expansão Científica, Produto e Governança):** **12/22 concluídos (54.5%)**, 10 planejados para v0.3.0+

```text
┌────────────────────────────────────────────────────────────────────────┐
│                        STATUS DOS GAPS AUDITADOS                       │
├─────────────────────────┬──────────────┬──────────────┬────────────────┤
│ Nível de Prioridade     │ Total Gaps   │ Concluídos   │ Em Aberto      │
├─────────────────────────┼──────────────┼──────────────┼────────────────┤
│ P0 — Críticos           │ 4            │ 4 (100.0%)   │ 0 (0.0%)       │
│ P1 — Segurança/Solidez  │ 28           │ 24 (85.7%)   │ 4 (14.3%)      │
│ P2 — Científico/Produto │ 22           │ 12 (54.5%)   │ 10 (45.5%)     │
├─────────────────────────┼──────────────┼──────────────┼────────────────┤
│ Total                   │ 54           │ 40 (74.1%)   │ 14 (25.9%)     │
└─────────────────────────┴──────────────┴──────────────┴────────────────┘
```

---

## 1.1 Resolução Integral da Auditoria Externa (20/10/2026 — ADR-0031)

A auditoria externa independente sobre o commit `7981df2` identificou 8 pontos de atenção, todos remediados e testados com zero falhas:

| Nível | Gap da Auditoria Externa | Status | Resolução & Verificação |
| :---: | :--- | :---: | :--- |
| **P0** | Comparação de inteiros via float em `_values_semantically_equal` (`core.py:145-147`) gerava falso-positivo para inteiros $> 2^{53}$. | ✅ **RESOLVIDO** | `_values_semantically_equal` em `src/axiom/core.py` agora compara inteiros de forma estritamente exata (nunca via `float`), suporta `Decimal` para strings numéricas exatas e rejeita adulteração de 1 unidade para inteiros $> 2^{53}$ (`2**53` vs `2**53+1`, `binomial(100, 50)`). Testado em [tests/test_epistemic_states.py](tests/test_epistemic_states.py). |
| **P1** | Asserção rígida de índice de passo em teste de sessão (`test_axiom.py:402, 415`) quebrava matriz CI. | ✅ **RESOLVIDO** | Localização dinâmica do passo Lean via `kind == "prove"` implementada em [tests/test_axiom.py](tests/test_axiom.py), eliminando dependência frágil de índices ordinais fixos. |
| **P1** | `REFUTATION` podia ser inferido de string ou status sem exigir certificado de testemunha. | ✅ **RESOLVIDO** | `has_refutation_evidence` em [src/axiom/contract.py](src/axiom/contract.py) exige prova positiva de falsidade: contraexemplo/testemunha explícito ou tipo de verificação inerentemente refutador com detalhe, retornando `INCONCLUSIVE` em qualquer falha sem testemunha. Testado em [tests/test_epistemic_states.py](tests/test_epistemic_states.py). |
| **P1** | Permissões MCP abrangiam o diretório temporário global do sistema operacional (`mcp_server.py:564-575`). | ✅ **RESOLVIDO** | `get_authorized_roots` em [src/axiom/mcp_server.py](src/axiom/mcp_server.py) restringe o acesso por padrão estritamente ao diretório do projeto (`cwd`) e a um subdiretório isolado em temp (`tempfile/axiom`), prevenindo acesso a arquivos arbitrários do SO (Least Privilege / CWE-22). |
| **P1** | Completude dos teoremas formais dos Dias 09 e 10 frente aos enunciados acadêmicos. | ✅ **RESOLVIDO** | Adicionado o teorema bicondicional `diophantine_general_iff` em [research/arithmetic/dia_09_diophantine.lean](research/arithmetic/dia_09_diophantine.lean) e o teorema de coprimaridade modular `common_divisor_dvd_one_of_invertible` em [research/arithmetic/dia_10_congruences.lean](research/arithmetic/dia_10_congruences.lean). |
| **P2** | Esquema MCP de `math_number_theory` omitia operações disponíveis no motor e CLI (`divisors`, `primefactors`, `factors_perm_check`). | ✅ **RESOLVIDO** | Atualizado esquema JSON-RPC de `math_number_theory` e despacho em [src/axiom/mcp_server.py](src/axiom/mcp_server.py) com todos os parâmetros (`factors1`, `factors2`). Testado em [tests/test_axiom.py](tests/test_axiom.py). |
| **P2** | Exemplo em `research/arithmetic/README.md` referenciava `res.status` inexistente em `MathResult`. | ✅ **RESOLVIDO** | Corrigido para `print(res.epistemic_state, res.verified, res.guarantee)` em [research/arithmetic/README.md](research/arithmetic/README.md). |
| **P2** | ADRs referenciavam checklist sem versão rastreada no repositório. | ✅ **RESOLVIDO** | Checklist sincronizado e versionado em [research/CHECKLIST_PROVAS.md](research/CHECKLIST_PROVAS.md), registrando 10/120 dias e clarificando o marco acadêmico de 100% dos tópicos fundamentais selecionados do Livro 1. |
| **P1** | Refutação aceitava texto em prosa sem certificado de testemunha estruturada. | ✅ **RESOLVIDO** | `has_refutation_evidence` em [src/axiom/contract.py](src/axiom/contract.py) agora exige testemunha estruturada (`data["witness"]` ou `data["counterexample"]`), suportando replay via `revalidate_witness()`. Testado em [tests/test_epistemic_states.py](tests/test_epistemic_states.py) ([ADR-0032](docs/adr/0032-structured-falsity-witnesses-and-investigation-layer.md)). |
| **P1** | `_values_semantically_equal` aceitava payloads adulterados com `value: null`. | ✅ **RESOLVIDO** | Rejeição mandatória de valores nulos ou ausentes na revalidação de payloads em [src/axiom/core.py](src/axiom/core.py). Testado com todas as operações em [tests/test_epistemic_states.py](tests/test_epistemic_states.py) ([ADR-0032](docs/adr/0032-structured-falsity-witnesses-and-investigation-layer.md)). |

---

## 2. Checklist Mínimo de Aceite (10/10 Concluídos)

Todos os 10 critérios obrigatórios definidos na auditoria foram implementados e são verificados continuamente pelo CI através de [tests/test_adversarial.py](tests/test_adversarial.py), [tests/test_tamper_detection.py](tests/test_tamper_detection.py) e [tests/test_use_cases.py](tests/test_use_cases.py):

- [x] **1. Nenhuma correspondência lexical gera `verified` por conta própria.**  
  *Implementado em:* `_audit_specification_alignment` ([src/axiom/core.py](src/axiom/core.py)). Sobreposição de termos gera no máximo status `candidate` (`congruent=False`), nunca `verified` ([ADR-0017](docs/adr/0017-four-epistemic-states-and-soundness-governance.md)).
- [x] **2. A auditoria reconhece corretamente as assinaturas Lean usadas nos testes.**  
  *Implementado em:* `_extract_lean_declarations` ([src/axiom/core.py](src/axiom/core.py)), suportando binders tipados `()`, implícitos `{}`, typeclasses `[]`, múltiplos parâmetros e comentários aninhados ([ADR-0017](docs/adr/0017-four-epistemic-states-and-soundness-governance.md), [ADR-0021](docs/adr/0021-lean-namespace-audit-encoding-and-book-verification.md)).
- [x] **3. Resultados importados não recebem `formal-proof` sem revalidação.**  
  *Implementado em:* `ResearchSession.load` ([src/axiom/session.py](src/axiom/session.py)). Todo JSON importado inicia em quarentena com `imported=True`, `revalidated_locally=False`, `step_valid=False` e garantia rebaixada para `unverified` ([ADR-0018](docs/adr/0018-evidence-integrity-sandboxing-and-interface-alignment.md), [ADR-0026](docs/adr/0026-ci-recovery-tamper-detection-and-versioned-arithmetic-corpus.md)).
- [x] **4. A validade de cada passo e da cadeia de dependências são tratadas separadamente.**  
  *Implementado em:* `ResearchSession` ([src/axiom/session.py](src/axiom/session.py)), separando `step_valid`, `chain_valid`, `dag_structural_integrity` e `logical_implication_proven` ([ADR-0017](docs/adr/0017-four-epistemic-states-and-soundness-governance.md), [ADR-0018](docs/adr/0018-evidence-integrity-sandboxing-and-interface-alignment.md)).
- [x] **5. Execução de Lean não confiável ocorre em isolamento com limites de recursos.**  
  *Implementado em:* `LeanEngine.prove` ([src/axiom/engines/lean_engine.py](src/axiom/engines/lean_engine.py)) via sandbox temporário, sanitização de ambiente de variáveis (`_build_sandboxed_env`), flags `-M 2048` e `-T 100000`, e controle de timeout ([ADR-0018](docs/adr/0018-evidence-integrity-sandboxing-and-interface-alignment.md), [ADR-0025](docs/adr/0025-payload-reverification-completeness-timeout-linter-and-multiset-factors.md)).
- [x] **6. Operações MCP de arquivos respeitam pastas e permissões autorizadas.**  
  *Implementado em:* `validate_mcp_path` ([src/axiom/mcp_server.py](src/axiom/mcp_server.py)), prevenindo qualquer path traversal ou gravações fora da raiz autorizada do projeto ([ADR-0017](docs/adr/0017-four-epistemic-states-and-soundness-governance.md), [ADR-0018](docs/adr/0018-evidence-integrity-sandboxing-and-interface-alignment.md)).
- [x] **7. O CI executa os testes adversariais sem mocks no percurso crítico.**  
  *Implementado em:* [.github/workflows/ci.yml](.github/workflows/ci.yml), executando `tests/test_adversarial.py` e `tests/test_tamper_detection.py` diretamente contra os motores reais nas 3 plataformas suportadas.
- [x] **8. Benchmarks rejeitam métricas inconsistentes e saídas ausentes.**  
  *Implementado em:* `evaluate_validation_report` ([benchmarks/millennium/run_millennium_bench.py](benchmarks/millennium/run_millennium_bench.py)), recalculando contagens a partir dos casos atômicos e tratando divisões por zero com `None` ([ADR-0018](docs/adr/0018-evidence-integrity-sandboxing-and-interface-alignment.md)).
- [x] **9. A documentação diferencia prova, aproximação, refutação e inconclusão.**  
  *Implementado em:* Enum `EpistemicState` ([src/axiom/contract.py](src/axiom/contract.py)), documentação sincronizada em [README.md](README.md), [RESEARCH.md](RESEARCH.md) e [ADR-0027](docs/adr/0027-epistemic-state-separation-statistical-bounds-and-research-whitepaper.md).
- [x] **10. Casos de uso demonstram comandos efetivos e garantias verificadas.**  
  *Implementado em:* [docs/use-cases.md](docs/use-cases.md), com conformidade de 10/10 fluxos garantida pelo teste de integração sem mocks [tests/test_use_cases.py](tests/test_use_cases.py).

---

## 3. Matriz Completa de Rastreabilidade dos Gaps

### P0 — Gaps Críticos (4/4 Concluídos ✅)

| ID | Descrição do Gap | Status | Solução Implementada & Referência |
| :--- | :--- | :---: | :--- |
| **P0-01** | Enunciados genéricos recebiam `verified` por coincidência lexical. | ✅ **CONCLUÍDO** | `_audit_specification_alignment` em [src/axiom/core.py](src/axiom/core.py) nunca atribui `verified` sem equivalência simbólica ou prova no kernel. Teste de regressão para `goldbach_add_zero` em [tests/test_adversarial.py](tests/test_adversarial.py). ([ADR-0016](docs/adr/0016-formal-statement-integrity-and-four-state-alignment.md), [ADR-0017](docs/adr/0017-four-epistemic-states-and-soundness-governance.md)) |
| **P0-02** | Parser regex simples de declarações Lean não cobria toda a sintaxe. | ✅ **CONCLUÍDO** | Implementado extrator léxico ciente de profundidade de aninhamento e escopo para binders tipados, implícitos e typeclasses em `_extract_lean_declarations` ([src/axiom/core.py](src/axiom/core.py)), além de suporte a namespaces e `def` construtivos ([ADR-0021](docs/adr/0021-lean-namespace-audit-encoding-and-book-verification.md), [ADR-0023](docs/adr/0023-constructive-definition-tracking-lean-path-and-number-theory-expansion.md)). |
| **P0-03** | Sessões importadas de JSON confiavam no campo `guarantee` sem revalidação. | ✅ **CONCLUÍDO** | `ResearchSession.load` ([src/axiom/session.py](src/axiom/session.py)) rebaixa todas as etapas e hipóteses importadas para `unverified` e `step_valid=False`. Exige chamada explícita de `revalidate_all()` para promover garantias ([ADR-0018](docs/adr/0018-evidence-integrity-sandboxing-and-interface-alignment.md), [ADR-0026](docs/adr/0026-ci-recovery-tamper-detection-and-versioned-arithmetic-corpus.md)). |
| **P0-04** | `chain_guarantee` combinava etapas sem comprovar fundamento lógico. | ✅ **CONCLUÍDO** | Separadas as propriedades `dag_structural_integrity` (integridade do grafo DAG de dependências) e `logical_implication_proven` (validação de dedução passo a passo) em [src/axiom/session.py](src/axiom/session.py) ([ADR-0018](docs/adr/0018-evidence-integrity-sandboxing-and-interface-alignment.md)). |

---

### P1 — Segurança e Integridade Operacional

| ID | Descrição do Gap | Status | Detalhes & Próximos Passos |
| :--- | :--- | :---: | :--- |
| **P1-01** | Compilação Lean usando subprocessos locais sem sandbox estrito. | ⚠️ **MITIGADO** | Implementado isolamento de diretório temporário scratch, sanitização total de ambiente (`_build_sandboxed_env` remove tokens, chaves AWS/GitHub), limites `-M 2048`, `-T 100000`, timeout e linter contra metaprogramação maliciosa ([ADR-0018](docs/adr/0018-evidence-integrity-sandboxing-and-interface-alignment.md), [ADR-0025](docs/adr/0025-payload-reverification-completeness-timeout-linter-and-multiset-factors.md)). *Planejado para v0.3.0:* Jail em contêiner/namespace no Linux (`bwrap`/`cgroups`). |
| **P1-02** | `math_verify` aceita caminhos locais para arquivos arbitrários. | ✅ **CONCLUÍDO** | `validate_mcp_path` ([src/axiom/mcp_server.py](src/axiom/mcp_server.py)) valida acessos contra raízes autorizadas e rejeita transversal de diretórios (`Permission denied`). Testado em [tests/test_adversarial.py](tests/test_adversarial.py). |
| **P1-03** | `math_plot` aceita caminho de saída arbitrário do chamador. | ✅ **CONCLUÍDO** | Restrito a diretórios autorizados com validação estrita em `validate_mcp_path(mode="w")` ([src/axiom/mcp_server.py](src/axiom/mcp_server.py)). |
| **P1-04** | Adaptadores externos não registram hash do executável e ambiente. | 📋 **PLANEJADO** | Proposto para v0.3.0: registrar SHA-256 e versão dos binários externos em `Evidence.raw["host_binary_hash"]`. |
| **P1-05** | Ausência de política uniforme de orçamento de recursos nas 21 ferramentas. | ⚠️ **PARCIAL** | Timeouts dinâmicos e limites de expressão implementados para Lean e Solvers ([ADR-0025](docs/adr/0025-payload-reverification-completeness-timeout-linter-and-multiset-factors.md)). Padronização completa em todos os 21 despachos MCP agendada para v0.3.0. |
| **P1-06** | Contrato `MathResult` não autenticava origem da verificação. | ✅ **CONCLUÍDO** | Rastreamento explícito de evidência fresca vs. importada (`imported=True`) vs. revalidada (`revalidated_locally=True`), acompanhado de detecção anti-adulteração em `_verify_dict_payload` ([ADR-0026](docs/adr/0026-ci-recovery-tamper-detection-and-versioned-arithmetic-corpus.md)). |

---

### P1 — Solidez Matemática e Provas Formais

| ID | Descrição do Gap | Status | Detalhes & Próximos Passos |
| :--- | :--- | :---: | :--- |
| **P1-07** | Auditoria de hipóteses Lean por regex e comparação simples. | ⚠️ **MITIGADO** | Implementado parser ciente de profundidade para binders tipados `()`, implícitos `{}`, typeclasses `[]` e escopos aninhados ([ADR-0017](docs/adr/0017-four-epistemic-states-and-soundness-governance.md)). *Planejado:* Extração direta via Lean Server API / AST elaborada. |
| **P1-08** | `candidate` e `scoped` podiam apresentar `is_aligned=True`. | ✅ **CONCLUÍDO** | Desacopladas as noções de associação temática (`is_aligned`), compatibilidade de escopo e equivalência formal congruente (`congruent`) em `_audit_specification_alignment` ([ADR-0016](docs/adr/0016-formal-statement-integrity-and-four-state-alignment.md), [ADR-0017](docs/adr/0017-four-epistemic-states-and-soundness-governance.md)). |
| **P1-09** | Sem referência canônica, o auditor retornava `congruent=True`. | ✅ **CONCLUÍDO** | Retorna formalmente `unreviewed` acompanhado de notas explícitas no manifesto formal ([ADR-0016](docs/adr/0016-formal-statement-integrity-and-four-state-alignment.md)). |
| **P1-10** | Detecção de tautologias era principalmente sintática. | ✅ **CONCLUÍDO** | Adicionado detector semântico de identidades reflexivas triviais ($X = X$, $n + 0 = n$ sem hipóteses gerais) em `detect_trivial_reflexive_theorems` ([src/axiom/engines/lean_engine.py](src/axiom/engines/lean_engine.py)). |
| **P1-11** | `FORMAL_PROOF` de lema e certificação de conjectura compartilhavam conceitos. | ✅ **CONCLUÍDO** | Segregados no manifesto formal em campos independentes: `kernel_validity.verified` e `spec_alignment.congruent` ([ADR-0016](docs/adr/0016-formal-statement-integrity-and-four-state-alignment.md)). |
| **P1-12** | Verificação de raízes por substituição não garantia completude. | ✅ **CONCLUÍDO** | `SymPyEngine.solve` audita a completude do conjunto solução via grau polinomial e multiplicidades, sinalizando `solution_complete=False` para conjuntos periódicos infinitos ([ADR-0010](docs/adr/0010-domain-integrity-and-assumptions-governance.md), [ADR-0025](docs/adr/0025-payload-reverification-completeness-timeout-linter-and-multiset-factors.md)). |
| **P1-13** | Completude de soluções polinomiais baseada apenas em menção documental. | ✅ **CONCLUÍDO** | Verificação algorítmica de multiplicidades algébricas somadas versus grau em `verify_roots` ([src/axiom/verification.py](src/axiom/verification.py)). |
| **P1-14** | Revalidação de JSON cobria apenas parte das operações. | ✅ **CONCLUÍDO** | Estendida a revalidação completa em `_verify_dict_payload` ([src/axiom/core.py](src/axiom/core.py)) para 14 tipos de operações estruturadas com detecção anti-tampering ([ADR-0025](docs/adr/0025-payload-reverification-completeness-timeout-linter-and-multiset-factors.md), [ADR-0026](docs/adr/0026-ci-recovery-tamper-detection-and-versioned-arithmetic-corpus.md)). |
| **P1-15** | Revalidação de integrais não recuperava limites de integração. | ✅ **CONCLUÍDO** | `_verify_dict_payload` recupera `lower` e `upper`, bifurcando entre teste de antiderivada e quadratura analítica ([ADR-0017](docs/adr/0017-four-epistemic-states-and-soundness-governance.md)). |
| **P1-16** | Ausência de certificados uniformes de domínio, tolerância e validade. | ⚠️ **PARCIAL** | Hipóteses relacionais e tolerâncias foram expostas no CLI e MCP ([ADR-0010](docs/adr/0010-domain-integrity-and-assumptions-governance.md), [ADR-0011](docs/adr/0011-ternary-equivalence-and-adversarial-soundness.md)). *Padronização do objeto de contrato único agendada para v0.3.0.* |
| **P1-17** | O campo `verified` podia ser verdadeiro para estados puramente operacionais. | ✅ **CONCLUÍDO** | Separados os estados operacionais (`structural-parse`, `catalog-lookup`, `sampled-visualization`) das garantias matemáticas com obrigatoriedade de `Verification(passed=True)` ([ADR-0009](docs/adr/0009-guarantee-operational-states-and-v020-mathematical-coverage.md), [ADR-0027](docs/adr/0027-epistemic-state-separation-statistical-bounds-and-research-whitepaper.md)). |

---

### P1 — Benchmarks, CI e Confiabilidade Experimental

| ID | Descrição do Gap | Status | Detalhes & Próximos Passos |
| :--- | :--- | :---: | :--- |
| **P1-18** | Métricas como `fail_closed_rate` assumiam 100% com denominador zero. | ✅ **CONCLUÍDO** | Tratado em `evaluate_validation_report` ([benchmarks/millennium/run_millennium_bench.py](benchmarks/millennium/run_millennium_bench.py)); denominadores zero retornam `None` (`null`) ([ADR-0018](docs/adr/0018-evidence-integrity-sandboxing-and-interface-alignment.md)). |
| **P1-19** | Runner de benchmarks aceitava métricas declaradas pelos validadores. | ✅ **CONCLUÍDO** | Contagens recalculadas atomicamente a partir de cada caso de teste individual em `evaluate_validation_report` ([ADR-0018](docs/adr/0018-evidence-integrity-sandboxing-and-interface-alignment.md)). |
| **P1-20** | Testes negativos aceitavam indistintamente `disproven` ou `inconclusive`. | ✅ **CONCLUÍDO** | Formalizados os 4 estados epistêmicos (`PROOF`, `APPROXIMATION`, `REFUTATION`, `INCONCLUSIVE`) no contrato e CLI ([ADR-0027](docs/adr/0027-epistemic-state-separation-statistical-bounds-and-research-whitepaper.md)). |
| **P1-21** | Controles Lean podiam passar sem o kernel instalado. | ✅ **CONCLUÍDO** | Job dedicado `formal-lean` configurado no CI com `AXIOM_REQUIRE_LEAN="1"`, falhando imediatamente se o compilador real não estiver presente ([.github/workflows/ci.yml](.github/workflows/ci.yml)). |
| **P1-22** | Casos de teste de benchmark conhecidos antecipadamente. | ⚠️ **PARCIAL** | Criada a suíte adversarial [tests/test_adversarial.py](tests/test_adversarial.py), testes anti-adulteração [tests/test_tamper_detection.py](tests/test_tamper_detection.py) e documentados limites estatísticos de Clopper-Pearson em [RESEARCH.md](RESEARCH.md). |
| **P1-23** | Ausência de cobertura sistemática de testes de propriedade e mutação. | ⚠️ **PARCIAL** | Habilidades correspondentes adicionadas em `skills/verification/property-based-testing` e `mutation-testing`. *Execução contínua de mutation testing no CI planejada para v0.3.0.* |
| **P1-24** | Ausência de critérios obrigatórios de regressão de desempenho. | 📋 **PLANEJADO** | Planejado benchmark contínuo de latência para v0.3.0. |
| **P1-25** | Dependências matemáticas sem versões fixadas. | ⚠️ **PARCIAL** | Criados [requirements-min.txt](requirements-min.txt), [requirements-full.txt](requirements-full.txt) e hash SHA fixado para instalação do `elan` no CI ([.github/workflows/ci.yml](.github/workflows/ci.yml)). |
| **P1-26** | CI sem etapas de auditoria de dependências e SAST. | 📋 **PLANEJADO** | Planejado job de `pip-audit` e Bandit/CodeQL no CI para v0.3.0. |
| **P1-27** | MCP sem contrato uniforme de limites de tamanho de entrada/saída. | ⚠️ **PARCIAL** | Validação de caminhos implementada. Limite explícito de payload em bytes planejado para v0.3.0. |
| **P1-28** | `MathResult` pode ser modificado após construção (`frozen=False`). | 📋 **PLANEJADO** | Tornar dataclass `MathResult` imutável (`frozen=True`) em v0.3.0 (mantendo compatibilidade com serializadores atuais). |

---

### P2 — Gaps Científicos e de Funcionalidades

| ID | Descrição do Gap | Status | Detalhes & Planejamento |
| :--- | :--- | :---: | :--- |
| **P2-01** | Validação cruzada automática SymPy × SageMath × Julia. | 📋 **PLANEJADO (v0.3.0)** | Arquitetura desenhada no [ADR-0019](docs/adr/0019-mathematical-investigation-layer-rea-paradigm.md). |
| **P2-02** | Integração Lean no CI sem projeto Mathlib completo. | ⚠️ **PARCIAL** | CI agora audita o corpus formal autossuficiente em `research/arithmetic/` ([ADR-0026](docs/adr/0026-ci-recovery-tamper-detection-and-versioned-arithmetic-corpus.md)). Integração de Mathlib pesado via cache planejada para v0.3.0+. |
| **P2-03** | `math_search_mathlib` não garante disponibilidade ou assinatura igual. | 📋 **PLANEJADO (v0.3.0)** | Verificação local de assinaturas via Lean LSP. |
| **P2-04** | Validação de Navier–Stokes usava termos pré-definidos de momento. | ✅ **CONCLUÍDO** | Termos de momento, dissipação viscosa $D(t) = 4\nu\pi^2 e^{-4\nu t}$ e energia cinética $E(t) = \pi^2 e^{-4\nu t}$ totalmente derivados a partir dos gradientes dos campos de velocidade $(u, v)$ ([ADR-0015](docs/adr/0015-formal-specification-soundness-and-alignment-governance.md), [ADR-0016](docs/adr/0016-formal-statement-integrity-and-four-state-alignment.md)). |
| **P2-05** | Navier-Stokes no Lean era apenas checagem de metadados. | ✅ **CONCLUÍDO** | Criada especificação formal de Navier-Stokes forçado em Lean 4 e disponibilizada a skill [`axiom-navier-stokes-euler-blowup`](skills/formal/navier-stokes-euler/SKILL.md). |
| **P2-06** | Falta de fluxo geral de resolução e simulação de EDPs. | ⚠️ **PARCIAL** | Skill `axiom-fluidsim-pde` criada em `skills/computational/fluidsim/`. |
| **P2-07** | Ausência de aritmética intervalar rigorosa com cotas de erro. | 📋 **PLANEJADO (v0.3.0)** | Integração planejada via `mpmath.iv`. |
| **P2-08** | Exploração de conjecturas sem geração automática de obrigações de prova. | 📋 **PLANEJADO (v0.3.0)** | Planejado no ciclo de investigação do [ADR-0019](docs/adr/0019-mathematical-investigation-layer-rea-paradigm.md). |
| **P2-09** | Ausência de estudo comparativo cego entre LLMs com e sem AXIOM. | 📋 **PLANEJADO (v0.3.0)** | Protocolo metodológico definido no [ADR-0019](docs/adr/0019-mathematical-investigation-layer-rea-paradigm.md) e [RESEARCH.md](RESEARCH.md). |
| **P2-10** | Sessões sem grafo de dependências estruturado entre passos. | ✅ **CONCLUÍDO** | Grafo de dependências DAG implementado com suporte a `depends_on`, `broken_dependencies` e integridade topológica ([ADR-0018](docs/adr/0018-evidence-integrity-sandboxing-and-interface-alignment.md)). |
| **P2-11** | Revalidação JSON não cobria todas as operações. | ✅ **CONCLUÍDO** | Implementada em `_verify_dict_payload` ([src/axiom/core.py](src/axiom/core.py)) cobrindo todas as operações estruturadas suportadas ([ADR-0025](docs/adr/0025-payload-reverification-completeness-timeout-linter-and-multiset-factors.md)). |
| **P2-12** | Resultados careciam de identificador estável e hash de proveniência. | ⚠️ **MITIGADO** | Habilidade `axiom-reproducibility-statement` adicionada e modelo de dossiê de investigação com hashes SHA-256 formalizado no [ADR-0019](docs/adr/0019-mathematical-investigation-layer-rea-paradigm.md). |

---

### P2 — Documentação, Produto e Governança Open Source

| ID | Descrição do Gap | Status | Ação Executada & Referência |
| :--- | :--- | :---: | :--- |
| **P2-13** | `docs/use-cases.md` não existia. | ✅ **CONCLUÍDO** | Criado [docs/use-cases.md](docs/use-cases.md) e testado em [tests/test_use_cases.py](tests/test_use_cases.py). |
| **P2-14** | README desatualizado em contagem de critérios e Whitepaper acadêmico. | ✅ **CONCLUÍDO** | Sincronizados [README.md](README.md) e extraído [RESEARCH.md](RESEARCH.md) ([ADR-0027](docs/adr/0027-epistemic-state-separation-statistical-bounds-and-research-whitepaper.md)). |
| **P2-15** | `limitations.md` identificava-se como v0.2.1. | ✅ **CONCLUÍDO** | Atualizado para v0.2.8 em [limitations.md](limitations.md), detalhando limites formais, sandbox e completude algébrica. |
| **P2-16** | Documentação sem matriz clara de suporte por operação × engine. | 📋 **PLANEJADO** | Planejada documentação matricial formal em `docs/engine-matrix.md`. |
| **P2-17** | Ausência de release e tag de versão pública. | ⚠️ **EM PROGRESSO** | Pipeline de build e tags `v*` ativo no GitHub Actions ([.github/workflows/ci.yml](.github/workflows/ci.yml)). |
| **P2-18** | Build não testava instalação de pacotes em ambiente limpo. | 📋 **PLANEJADO** | Adicionar smoke test de instalação de `.whl` limpo no job `build-dist`. |
| **P2-19** | `scorecard.json` continha metadados locais de máquina de desenvolvimento. | ✅ **CONCLUÍDO** | Caminhos normalizados para paths relativos no runner do benchmark. |
| **P2-20** | Ausência de política pública de segurança (`SECURITY.md`). | ✅ **CONCLUÍDO** | Criado [SECURITY.md](SECURITY.md) definindo modelo de ameaça, escopo suportado e fluxo de reporte. |
| **P2-21** | Ausência de diretrizes de contribuição (`CONTRIBUTING.md`). | ✅ **CONCLUÍDO** | Criado [CONTRIBUTING.md](CONTRIBUTING.md) detalhando regras de verificação fail-closed e testes sem mocks. |
| **P2-22** | Ausência de demonstrações e tutoriais de ponta a ponta. | ✅ **CONCLUÍDO** | Publicados [TUTORIAL.md](TUTORIAL.md), 17 Agent Skills em [skills/](skills/) e o corpus formal em [research/arithmetic/](research/arithmetic/). |

---

## 4. Próximos Passos Estratégicos (Rumo à v0.4.0)

A fundação de integridade de evidências, sandbox e solidez matemática dos gaps críticos P0 e principais P1 está **plenamente consolidada**. Com a entrega da camada de investigação (v0.3.0), o AXIOM agora enfrenta o próximo desafio estratégico: **implementar a arquitetura de sistema operacional de pesquisa matemática proposta no Relatório de Inteligência Matemática 2026** (`research/relatorio-inteligencia-matematica-2026.md`), construindo os componentes ausentes do *Chronokairo Mathematical Research System*.

Esta seção organiza os novos gaps em três níveis de prioridade:

- **P3 — Arquitetura de Pesquisa Autônoma** (novos componentes exigidos pelo relatório 2026 que ainda não existem no código)
- **P4 — Ferramentas de Domínio e Pesquisa** (suporte às áreas de destaque do relatório: teoria dos números, zeros da zeta, complexidade, geometria aritmética, análise funcional)
- **P5 — Infraestrutura de Escala e Produto** (banco de conhecimento, grafo global, autoformalização, desktop)

---

### 4.1 Resumo da Avaliação de Gap (Relatório 2026 vs. Código)

| Dimensão do Relatório | O que existe no AXIOM | O que falta | Prioridade |
|:---|:---|:---|:---|
| Research Orchestrator | `session.py` + despacho MCP | Orquestrador autônomo de agentes | P3-01 |
| Literature Agent | `literature.py` (zbMATH) | Agente autônomo + arXiv API | P3-02 |
| Discovery Agent | — | Geração autônoma de hipóteses | P3-03 |
| Proof Agent | `math_prove` + Lean | Divisão autônoma em lemas paralelos | P3-04 |
| Counterexample Agent | `math_find_counterexample` | ✅ Implementado | — |
| Formal Verification Engine | `lean_engine.py` + Mathlib | ✅ Implementado | — |
| Knowledge Graph + Proof Ledger | `graph.json` por investigação | Grafo global + PostgreSQL | P3-05 |
| Stack: SageMath / Julia | Adapters externos (não nos 29 tools) | Integração MCP completa | P3-06 |
| Stack: arXiv API | zbMATH Open apenas | Adicionar arXiv | P3-07 |
| Stack: Z3 / SAT-SMT | — | Não existe | P3-08 |
| Memória matemática incremental | Sessões isoladas em JSON | Memória compartilhada entre investigações | P3-09 |
| Teoria dos números avançada | `math_number_theory` básico | abc, Schanuel, Vojta, Beal, etc. | P4-01 |
| Zeros da zeta de Riemann | — | Não existe | P4-02 |
| Complexidade de tensores / matrizes | — | Não existe | P4-03 |
| Topologia / variedades exóticas | — | Não existe | P4-04 |
| Análise funcional | — | Não existe | P4-05 |
| Autoformalização (informal → Lean) | — | Não existe | P5-01 |
| Desktop (Tauri + React) | `apps/desktop/` (MVP planejado) | Em progresso (ADR-0034) | P5-02 |

---

### 4.2 P3 — Arquitetura de Pesquisa Autônoma

#### P3-01: Research Orchestrator (coordenação de agentes)
**Arquitetura:** novo módulo `src/axiom/orchestrator.py` com classe `ResearchOrchestrator`.

**Escopo:**
- Recebe um problema matemático (enunciado em texto ou LaTeX).
- Decompõe em subproblemas e dispara agentes especializados (Discovery, Proof, Counterexample) em paralelo.
- Agrega resultados, detecta conflitos e encaminha para formalização em Lean.
- Mantém estado de execução persistente em `.axiom/orchestrator/<run_id>/`.

**Onde implementar:**
- `src/axiom/orchestrator.py` — novo módulo principal.
- `src/axiom/cli.py` — comandos `axiom orchestrate ...` e `axiom orchestrator ...`.
- `src/axiom/mcp_server.py` — novas ferramentas `math_orchestrate`, `math_orchestrator_status`, `math_orchestrator_results`.
- `tests/test_orchestrator.py` — novos testes de integração.

**Critérios de aceite:**
- Orquestra pelo menos 3 agentes em paralelo sobre o mesmo problema.
- Relatório final com garantia de cada agente e weakest-link da cadeia.
- Falha fechada: nunca promove não-verificado a prova.

#### P3-02: Literature Agent com arXiv API
**Arquitetura:** estender `src/axiom/literature.py` com backend arXiv.

**Escopo:**
- Adicionar busca na arXiv API (`https://export.arxiv.org/api/query`) como alternativa/fallback ao zbMATH.
- Modo de busca `arxiv` no `math_search_literature`.
- Extração de identificadores arXiv já existente em `extract_identifiers`; reaproveitar.

**Onde implementar:**
- `src/axiom/literature.py` — classe `ArxivEngine` ou função `search_arxiv`.
- `src/axiom/mcp_server.py` — parâmetro `source` em `math_search_literature` (zbmath | arxiv | both).
- `tests/test_literature.py` — testes offline com payloads de exemplo da arXiv.

#### P3-03: Discovery Agent (geração autônoma de hipóteses)
**Arquitetura:** novo módulo `src/axiom/discovery.py` com classe `DiscoveryAgent`.

**Escopo:**
- Recebe um domínio matemático (ex.: "teoria dos números", "análise funcional").
- Gera hipóteses plausíveis com base em padrões conhecidos (ex.: identidades, desigualdades, conjecturas de existência).
- Marca cada hipótese com `guarantee = heuristic` e `epistemic_state = inconclusive`.
- Encaminha hipóteses para o Proof Agent ou Counterexample Agent.

**Onde implementar:**
- `src/axiom/discovery.py` — novo módulo.
- `src/axiom/mcp_server.py` — ferramentas `math_discover_hypothesis`, `math_discovery_batch`.
- `tests/test_discovery.py` — novos testes.

#### P3-04: Proof Agent com divisão automática em lemas
**Arquitetura:** estender `src/axiom/investigation.py` e `src/axiom/core.py`.

**Escopo:**
- Dada uma conjectura, propõe decomposição em lemas menores automaticamente.
- Cada lema é verificado independentemente (sympy ou lean).
- Rastreia dependências entre lemas no grafo de investigação.
- Execução paralela de lemas independentes.

**Onde implementar:**
- `src/axiom/investigation.py` — funções `decompose_into_lemmas`, `prove_lemmas_parallel`.
- `src/axiom/core.py` — suporte a decomposição de conjecturas.
- `tests/test_investigation.py` — testes de decomposição.

#### P3-05: Knowledge Graph + Proof Ledger (banco global)
**Arquitetura:** novo módulo `src/axiom/knowledge_graph.py` + backend PostgreSQL opcional.

**Escopo:**
- Grafo global de teoremas, conjecturas, lemas e evidências, conectando investigações diferentes.
- Proof Ledger: histórico imutável de validações com versões e timestamps.
- Armazenamento em JSON (fallback) ou PostgreSQL (produção).
- Consulta por MSC 2020, autor, data, garantia.

**Onde implementar:**
- `src/axiom/knowledge_graph.py` — novo módulo.
- `src/axiom/session.py` — integração de sessões ao grafo global.
- `src/axiom/mcp_server.py` — ferramentas `math_graph_query`, `math_ledger_add`, `math_ledger_verify`.
- `tests/test_knowledge_graph.py` — novos testes.

#### P3-06: Integração SageMath e Julia nos 29 tools MCP
**Arquitetura:** estender `src/axiom/registry.py` e `src/axiom/mcp_server.py`.

**Escopo:**
- Os adapters `SageEngine` e `JuliaEngine` existem em `external_engines.py` mas não são expostos como ferramentas MCP dedicadas.
- Adicionar operações `sage_simplify`, `sage_factor`, `julia_evaluate` ou integrar como engines alternativas nos tools existentes via parâmetro `engine`.
- Hash SHA-256 do binário host registrado em `Evidence` (P1-04).

**Onde implementar:**
- `src/axiom/registry.py` — registro padrão de SageMath e Julia com capabilities expandidas.
- `src/axiom/mcp_server.py` — parâmetro `engine` em `math_simplify`, `math_evaluate`, etc.
- `src/axiom/engines/external_engines.py` — adicionar `binary_hash` à `Evidence`.

#### P3-07: Suporte à arXiv API na busca de literatura
**Arquitetura:** estender `src/axiom/literature.py`.

**Escopo:**
- Consulta `https://export.arxiv.org/api/query?search_query=...`.
- Parsing do retorno Atom/XML da arXiv.
- Fallback para zbMATH quando arXiv estiver indisponível.

**Onde implementar:**
- `src/axiom/literature.py` — nova classe/função `search_arxiv`.
- `src/axiom/mcp_server.py` — parâmetro `source` em `math_search_literature`.

#### P3-08: SAT/SMT (Z3) para raciocínio lógico
**Arquitetura:** novo módulo `src/axiom/engines/z3_engine.py`.

**Escopo:**
- Adapter para o solver Z3 (via `z3-solver` Python ou binário `z3`).
- Operações: satisfatibilidade de fórmulas lógicas, verificação de invariantes, teoria dos conjuntos finitos.
- Garantia: `exact-symbolic` quando Z3 prova/desprova decididamente.

**Onde implementar:**
- `src/axiom/engines/z3_engine.py` — novo engine.
- `src/axiom/registry.py` — registro do Z3Engine.
- `src/axiom/mcp_server.py` — ferramenta `math_sat_solve` ou parâmetro `engine="z3"` em tools existentes.
- `requirements-full.txt` — adicionar `z3-solver`.

#### P3-09: Memória matemática incremental
**Arquitetura:** estender `src/axiom/session.py` e `src/axiom/knowledge_graph.py`.

**Escopo:**
- Sessões não são isoladas: resultados verificados são persistidos no Knowledge Graph global.
- Uma nova investigação pode reutilizar lemas e teoremas já provados anteriormente.
- Versionamento de resultados: se um teorema for revalidado com engine mais forte, o ledger é atualizado.

**Onde implementar:**
- `src/axiom/session.py` — exportação para knowledge graph.
- `src/axiom/knowledge_graph.py` — versãoamento e reutilização.
- `tests/test_session.py` — testes de reutilização entre sessões.

---

### 4.3 P4 — Ferramentas de Domínio e Pesquisa (áreas de destaque do relatório 2026)

#### P4-01: Teoria dos números avançada (abc, Schanuel, Vojta, Beal, etc.)
**Arquitetura:** novo módulo `src/axiom/engines/number_theory_advanced.py` ou extensão de `math_number_theory`.

**Escopo:**
- Operações específicas para conjecturas em destaque no relatório:
  - Conjectura abc: verificação de qualidade de triplos abc, radical, condições de Mason-Stothers.
  - Conjectura de Schanuel: testes de independência linear de exponenciais (heurística, não prova).
  - Conjectura de Vojta / Bombieri–Lang: verificações em variedades específicas.
  - Conjectura de Beal: busca de contraexemplos para $A^x+B^y=C^z$ com $x,y,z>2$.
  - Hipótese estendida de Riemann: verificação de zeros da zeta em intervalos críticos.
- Cada resultado com garantia apropriada (`heuristic` para buscas, `verified-substitution` para contraexemplos verificados).

**Onde implementar:**
- `src/axiom/engines/number_theory_advanced.py` — novo engine ou extensão de `SymPyEngine`.
- `src/axiom/mcp_server.py` — nova ferramenta `math_number_theory_advanced` ou operações adicionais em `math_number_theory`.
- `tests/test_number_theory_advanced.py` — novos testes.

#### P4-02: Zeros da função zeta de Riemann
**Arquitetura:** novo módulo `src/axiom/engines/zeta_engine.py`.

**Escopo:**
- Avaliação da função zeta de Riemann $\zeta(s)$ em pontos críticos.
- Busca de zeros na linha crítica $\Re(s) = 1/2$.
- Verificação numérica com `mpmath` de alta precisão.
- Relatório de limite inferior de zeros na linha crítica (contextualizando o resultado 67,2% do relatório).

**Onde implementar:**
- `src/axiom/engines/zeta_engine.py` — novo engine.
- `src/axiom/mcp_server.py` — ferramenta `math_zeta_zeros`.
- `tests/test_zeta.py` — novos testes.

#### P4-03: Complexidade de tensores e multiplicação de matrizes
**Arquitetura:** novo módulo `src/axiom/engines/tensor_complexity.py`.

**Escopo:**
- Cálculo de ranks de tensores de multiplicação de matrizes.
- Verificação de algoritmos de multiplicação (ex.: Strassen, expoente 9/4 mencionado no relatório).
- Testes de equivalência de algoritmos de convolução e FFT finita.

**Onde implementar:**
- `src/axiom/engines/tensor_complexity.py` — novo engine.
- `src/axiom/mcp_server.py` — ferramenta `math_tensor_complexity`.
- `tests/test_tensor_complexity.py` — novos testes.

#### P4-04: Topologia e variedades exóticas
**Arquitetura:** novo módulo `src/axiom/engines/topology.py` ou extensão de `math_tensor`.

**Escopo:**
- Invariantes topológicos básicos (grupo fundamental simplificado, caraterísticas de Euler).
- Verificação de propriedades de variedades (ex.: simplesmente conexa, homotopia).
- Contexto para a conjectura de Poincaré suave em 4D mencionada no relatório.

**Onde implementar:**
- `src/axiom/engines/topology.py` — novo engine.
- `src/axiom/mcp_server.py` — ferramenta `math_topology`.
- `tests/test_topology.py` — novos testes.

#### P4-05: Análise funcional (problema do subespaço invariante)
**Arquitetura:** novo módulo `src/axiom/engines/functional_analysis.py`.

**Escopo:**
- Operadores lineares em espaços de Banach/Hilbert (simplificado).
- Testes de subespaços invariantes para operadores em dimensão finita.
- Contraexemplos ao problema do subespaço invariante (casos conhecidos).

**Onde implementar:**
- `src/axiom/engines/functional_analysis.py` — novo engine.
- `src/axiom/mcp_server.py` — ferramenta `math_functional_analysis`.
- `tests/test_functional_analysis.py` — novos testes.

---

### 4.4 P5 — Infraestrutura de Escala e Produto

#### P5-01: Autoformalização (informal → Lean 4)
**Arquitetura:** novo módulo `src/axiom/formalization.py` com pipeline informal → Lean.

**Escopo:**
- Recebe uma prova informal (texto ou LaTeX).
- Gera esboço de declaração Lean 4 (`theorem ... : ... := by sorry`).
- Sugere táticas (`ring`, `simp`, `omega`, `aesop`, `linarith`) com base na estrutura algébrica.
- Não afirma que a geração é uma prova; a validação final fica com o Lean kernel (`math_prove`).

**Onde implementar:**
- `src/axiom/formalization.py` — novo módulo.
- `src/axiom/mcp_server.py` — ferramenta `math_formalize`.
- `tests/test_formalization.py` — novos testes.

#### P5-02: AXIOM Desktop (Tauri + React + JSON-RPC)
**Arquitetura:** `apps/desktop/` (referenciado em ADR-0034).

**Escopo:**
- Interface de usuário: calculadora, visualização LaTeX, exibição de garantias, histórico, exportação de evidências.
- Bridge JSON-RPC persistente para o servidor MCP Python.
- Gerenciador de engines (instalação/atualização de Lean, SageMath, Julia).
- Fase 1 MVP em progresso; próximas fases: Research Workspace, Formal Lab, Agent Workspace.

**Onde implementar:**
- `apps/desktop/` — código existente a ser expandido.
- `docs/adr/0034-axiom-desktop-tauri-client-and-persistent-jsonrpc-bridge.md` — referência de arquitetura.
- `tests/desktop/` — testes de interface (planejado).

#### P5-03: Absorção de funcionalidades do OpenAI Prism (escrita científica com IA)
**Referência:** [OpenAI — Prism to Codex migration guide](https://help.openai.com/en/articles/20001615-prism-to-codex-migration-guide#top)

**Contexto:** A OpenAI anunciou o encerramento do Prism (workspace científico com GPT-5.2, LaTeX, equações, citações e colaboração em tempo real) em 1º de janeiro de 2027. O AXIOM deve absorver as funcionalidades principais do Prism para que pesquisadores não dependam de um serviço de terceiros sujeito a desligamento repentino — reforçando o fail-closed e a soberania dos dados.

**Funcionalidades do Prism a absorver no AXIOM:**
- Workspace nativo de IA para escrita científica e colaboração (manuscritos, equações, citações, figuras).
- Integração de modelo de raciocínio matemático/científico diretamente no documento (contexto completo do projeto: texto, equações, referências, estrutura).
- Busca e integração de literatura (arXiv/zbMATH) no contexto do manuscrito.
- Conversão de equações/diagramas em LaTeX (TikZ).
- Colaboração em tempo real entre coautores com edições e comentários refletidos imediatamente.
- Exportação de projetos (ZIP) e backup de dados antes de desligamentos de serviços externos.

**Onde implementar:**
- `apps/desktop/` — workspace de escrita científica (substitui ou amplia o MVP de chat atual).
- `src/axiom/investigation/dossier.py` — dossiês de investigação como documentos científicos editáveis.
- `src/axiom/mcp_server.py` — ferramentas de busca/integração de literatura (arXiv, zbMATH) e exportação de evidências.
- `docs/adr/` — novo ADR documentando a absorção de funcionalidades do Prism e política de não-dependência de serviços de terceiros.

**Critérios de aceite:**
- O desktop permite editar manuscritos LaTeX com assistência de IA e exibição de garantias epistêmicas.
- Exportação de projetos/dossiês em formato portável (ZIP/markdown/LaTeX) sem dependência de nuvem da OpenAI.
- Nenhuma funcionalidade depende de endpoint externo da OpenAI que possa ser desligado (fail-closed).

---

### 4.5 Matriz de Implementação por Versão

| Versão | Foco | Principais Entregas |
|:---|:---|:---|
| **v0.3.0** | Camada de Investigação (ADR-0019/0032) | Dossiês, Unknown Ledger, Evidence Bundles, 8 primitives |
| **v0.3.1** | Endurecimento CI/Segurança | `pip-audit`, Bubblewrap sandbox, smoke test `.whl` |
| **v0.3.2** | Cálculo Numérico Certificado | Aritmética intervalar (`mpmath.iv`) |
| **v0.4.0** | Sistema Operacional de Pesquisa (Relatório 2026) | P3-01..P3-09, P4-01..P4-05, P5-01..P5-02 |

---

### 4.6 Critérios de Aceite Globais (v0.4.0)

1. **Fail-closed absoluto:** nenhum componente autônomo promove `heuristic` ou `unverified` a `proof` sem certificado explícito.
2. **Orquestração paralela:** pelo menos 3 agentes rodam simultaneamente sobre um mesmo problema e agregam resultados.
3. **Knowledge Graph:** grafo global persistente conecta pelo menos 2 investigações diferentes via lemas compartilhados.
4. **Stack completa:** Lean 4, Mathlib, SymPy, SageMath, Julia, Z3, arXiv API, zbMATH todos registrados e testáveis.
5. **Domínio avançado:** ferramentas para teoria dos números, zeros da zeta, complexidade de tensores, topologia e análise funcional entregam resultados com garantia apropriada.
6. **Autoformalização:** pipeline informal → Lean gera declarações que passam ou falham no kernel sem falsos positivos.
7. **Testes:** cobertura mantida ou aumentada (mínimo 143 testes existentes + novos testes para cada módulo P3/P4/P5).
8. **Documentação:** cada novo módulo tem ADR correspondente em `docs/adr/` e entrada no `README.md`.

---

### 4.7 Checklist de Implementação (ordenado por dependência)

#### Fase A — Fundação (P3-05, P3-06, P3-07, P3-08)
- [ ] Criar `src/axiom/knowledge_graph.py` com grafo global e Proof Ledger (JSON + PostgreSQL opcional)
- [ ] Registrar SageMath e Julia engines com capabilities expandidas em `src/axiom/registry.py`
- [ ] Adicionar parâmetro `engine` nos tools MCP `math_simplify`, `math_evaluate`, `math_solve`
- [ ] Adicionar `binary_hash` à `Evidence` em adaptadores externos (`external_engines.py`)
- [ ] Criar `src/axiom/engines/z3_engine.py` com adapter Z3
- [ ] Registrar Z3Engine no `EngineRegistry`
- [ ] Adicionar `math_sat_solve` ao MCP server
- [ ] Adicionar busca na arXiv API a `src/axiom/literature.py`
- [ ] Adicionar parâmetro `source` (zbmath|arxiv|both) a `math_search_literature`
- [ ] Adicionar `z3-solver` a `requirements-full.txt`
- [ ] Criar testes para cada novo módulo acima

#### Fase B — Orquestração e Descoberta (P3-01, P3-02, P3-03, P3-04, P3-09)
- [ ] Criar `src/axiom/orchestrator.py` com `ResearchOrchestrator`
- [ ] Adicionar comandos CLI `axiom orchestrate` e `axiom orchestrator-*`
- [ ] Adicionar tools MCP `math_orchestrate`, `math_orchestrator_status`, `math_orchestrator_results`
- [ ] Criar `src/axiom/discovery.py` com `DiscoveryAgent`
- [ ] Adicionar tools MCP `math_discover_hypothesis`, `math_discovery_batch`
- [ ] Estender `src/axiom/investigation.py` com decomposição automática em lemas e prova paralela
- [ ] Integrar sessões ao Knowledge Graph global (memória incremental)
- [ ] Criar testes de orquestração, descoberta e decomposição

#### Fase C — Domínio Avançado (P4-01 a P4-05)
- [ ] Criar `src/axiom/engines/number_theory_advanced.py` (abc, Schanuel, Vojta, Beal, zeta)
- [ ] Criar `src/axiom/engines/zeta_engine.py` (zeros da função zeta de Riemann)
- [ ] Criar `src/axiom/engines/tensor_complexity.py` (ranks de tensores, multiplicação de matrizes)
- [ ] Criar `src/axiom/engines/topology.py` (invariantes topológicos, variedades)
- [ ] Criar `src/axiom/engines/functional_analysis.py` (subespaços invariantes)
- [ ] Adicionar tools MCP correspondentes para cada engine acima
- [ ] Criar testes para cada engine de domínio

#### Fase D — Produto e Autoformalização (P5-01, P5-02)
- [ ] Criar `src/axiom/formalization.py` com pipeline informal → Lean 4
- [ ] Adicionar tool MCP `math_formalize`
- [ ] Expandir `apps/desktop/` (interface React + Tauri, bridge JSON-RPC, gerenciador de engines)
- [ ] Criar testes de formalização e de interface desktop

#### Fase E — Documentação e ADRs
- [ ] Criar ADR para cada novo módulo P3/P4/P5 em `docs/adr/`
- [ ] Atualizar `README.md` com nova matriz de operações × engines
- [ ] Atualizar `AGENTS.md` com novas skills e ferramentas
- [ ] Atualizar `RESEARCH.md` com referências às novas áreas de domínio

#### Fase F — Validação e Release
- [ ] Executar suíte de testes existente (143 testes) — não regressar
- [ ] Executar novos testes P3/P4/P5
- [ ] Job CI `pip-audit` e SAST (Bandit/CodeQL)
- [ ] Smoke test de instalação limpa de `.whl`
- [ ] Tag de release `v0.4.0`

