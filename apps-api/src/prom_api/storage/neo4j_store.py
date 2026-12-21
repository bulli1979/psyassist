from __future__ import annotations

from typing import Any

from prom_api.models import Patient


class Neo4jGraphStore:
    def __init__(self, bolt_url: str, user: str, password: str) -> None:
        try:
            from neo4j import GraphDatabase  # type: ignore
        except ImportError as e:
            raise RuntimeError(
                "storage.graph.strategy=neo4j erfordert neo4j. "
                "pip install neo4j oder strategy=local nutzen."
            ) from e
        self._driver = GraphDatabase.driver(bolt_url, auth=(user, password))

    def close(self) -> None:
        self._driver.close()

    def upsert_patient_node(self, patient: Patient) -> None:
        with self._driver.session() as session:
            session.run(
                """
                MERGE (p:Patient {id: $id})
                SET p.age = $age, p.sex = $sex, p.external_ref = $external_ref,
                    p.diagnoses = $diagnoses,
                    p.admitted_at = $admitted_at,
                    p.discharged_at = $discharged_at,
                    p.discharge_notes = $discharge_notes,
                    p.in_treatment = $in_treatment,
                    p.emi_score = $emi_score
                """,
                id=patient.id,
                age=patient.age,
                sex=patient.sex,
                external_ref=patient.external_ref,
                diagnoses=patient.diagnoses,
                admitted_at=patient.admitted_at.isoformat() if patient.admitted_at else None,
                discharged_at=patient.discharged_at.isoformat() if patient.discharged_at else None,
                discharge_notes=patient.discharge_notes,
                in_treatment=patient.discharged_at is None,
                emi_score=patient.emi_score,
            )
            for med in patient.medications:
                session.run(
                    """
                    MATCH (p:Patient {id: $pid})
                    MERGE (m:Medication {name: $name})
                    MERGE (p)-[:TAKES]->(m)
                    """,
                    pid=patient.id,
                    name=med.name,
                )

    def similar(
        self,
        *,
        diagnoses: list[str],
        age: int | None,
        sex: str | None,
        limit: int = 10,
        exclude_id: str | None = None,
    ) -> list[dict[str, Any]]:
        with self._driver.session() as session:
            result = session.run(
                """
                MATCH (p:Patient)
                WHERE ($exclude_id IS NULL OR p.id <> $exclude_id)
                WITH p,
                     size([d IN coalesce(p.diagnoses, []) WHERE d IN $diagnoses]) AS overlap,
                     CASE WHEN $sex IS NOT NULL AND p.sex = $sex THEN 0.5 ELSE 0 END AS sex_score,
                     CASE WHEN $age IS NOT NULL AND p.age IS NOT NULL
                          THEN 1.0 - (abs(p.age - $age) / 20.0) ELSE 0 END AS age_score
                WITH p, (toFloat(overlap) / CASE WHEN size($diagnoses)=0 THEN 1 ELSE size($diagnoses) END)
                     + sex_score + CASE WHEN age_score < 0 THEN 0 ELSE age_score END AS score
                WHERE score > 0
                RETURN p.id AS id, p.age AS age, p.sex AS sex, p.diagnoses AS diagnoses,
                       p.external_ref AS external_ref, score
                ORDER BY score DESC LIMIT $limit
                """,
                diagnoses=diagnoses,
                age=age,
                sex=sex,
                limit=limit,
                exclude_id=exclude_id,
            )
            return [dict(r) for r in result]
