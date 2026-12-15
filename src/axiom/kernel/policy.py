"""Políticas de promoção de garantia e estado epistêmico (fail-closed).

Regras fundamentais:
1. Nenhum agente ou engine externo pode definir EpistemicState.PROOF diretamente.
2. A promoção para PROOF exige Verification(passed=True) + garantia >= verified-substitution.
3. Resultados importados iniciam em quarentena (unverified) e precisam de revalidação explícita.
4. O weakest-link de uma cadeia de dependências é a garantia mais fraca de qualquer nó.
"""

from __future__ import annotations

from typing import Any

from axiom.kernel.types import EpistemicState, Guarantee, MathResult, Verification


class KernelPolicy:
    """Política única de validação do núcleo AXIOM."""

    # Garantias que qualificam como "mathematical claim" (nível >= 2)
    MATHEMATICAL_CLAIM_GUARANTEES = {
        Guarantee.FORMAL_PROOF,
        Guarantee.EXACT_SYMBOLIC,
        Guarantee.VERIFIED_SUBSTITUTION,
        Guarantee.NUMERICAL_APPROXIMATION,
    }

    # Só o Lean Engine (ou verificações exatas certificadas) pode emitir FORMAL_PROOF
    FORMAL_PROOF_ENGINES = {"lean", "lean4", "axiom-lean"}

    @classmethod
    def can_promote_to_proof(
        cls,
        result: MathResult,
        engine_name: str | None = None,
    ) -> bool:
        """Retorna True apenas se o resultado merece EpistemicState.PROOF."""
        if not result.ok:
            return False

        # Garantia mínima exigida para PROOF
        if result.guarantee not in (
            Guarantee.FORMAL_PROOF,
            Guarantee.EXACT_SYMBOLIC,
            Guarantee.VERIFIED_SUBSTITUTION,
            Guarantee.NUMERICAL_APPROXIMATION,
        ):
            return False

        # Verificação independente obrigatória
        if not result.verification or not result.verification.passed:
            return False

        # FORMAL_PROOF só vem do engine Lean (ou equivalente certificado)
        if result.guarantee == Guarantee.FORMAL_PROOF:
            if engine_name not in cls.FORMAL_PROOF_ENGINES:
                return False

        return True

    @classmethod
    def weakest_link(
        cls,
        guarantees: list[Guarantee],
    ) -> Guarantee:
        """Retorna a garantia mais fraca de uma cadeia de dependências."""
        if not guarantees:
            return Guarantee.UNVERIFIED
        current = guarantees[0]
        for g in guarantees[1:]:
            current = current.weakest(g)
        return current

    @classmethod
    def quarantine_imported(cls, result: MathResult) -> MathResult:
        """Rebaixa um resultado importado para unverified até revalidação explícita."""
        from axiom.kernel.types import Evidence, Verification

        # Mantém o value original, mas rebaixa a garantia
        return MathResult(
            kind=result.kind,
            input=result.input,
            ok=result.ok,
            value=result.value,
            value_str=result.value_str,
            latex=result.latex,
            variables=result.variables,
            guarantee=Guarantee.UNVERIFIED,
            evidence=Evidence(
                engine=result.evidence.engine if result.evidence else "imported",
                engine_version=result.evidence.engine_version if result.evidence else "unknown",
                method="imported-quarantined",
                steps=list(result.evidence.steps) if result.evidence else [],
                limitations=["Resultado importado em quarentena: requer revalidação explícita via kernel"],
                reproducible_with=result.evidence.reproducible_with if result.evidence else None,
                raw=dict(result.evidence.raw) if result.evidence else {},
            ),
            verification=Verification(
                kind="quarantine",
                passed=False,
                detail="Importado sem revalidação local — garantia rebaixada para unverified",
                checks=0,
            ),
            warnings=list(result.warnings) + ["quarantined: not independently revalidated"],
        )

    @classmethod
    def validate_refutation(cls, result: MathResult) -> bool:
        """Uma refutação só é válida se houver testemunha estruturada (counterexample/witness)."""
        if result.epistemic_state != EpistemicState.REFUTATION:
            return False
        ver = result.verification
        if not ver or not ver.passed:
            return False
        data = ver.data or {}
        return bool(data.get("counterexample") or data.get("witness"))
