"""Microsoft Fabric BI semantic model with DirectLake, measures, relationships and RLS."""
from __future__ import annotations

from dataclasses import dataclass, field
from enum import Enum
from typing import Optional


class StorageMode(Enum):
    DIRECT_LAKE = "DirectLake"
    DIRECTQUERY = "DirectQuery"
    IMPORT = "Import"


class MeasureType(Enum):
    BASE = "Base"
    CALCULATED = "Calculated"
    KPI = "KPI"


class RelationshipCardinality(Enum):
    ONE_TO_MANY = "1:M"
    MANY_TO_ONE = "M:1"
    MANY_TO_MANY = "M:M"
    ONE_TO_ONE = "1:1"


class RLSOperator(Enum):
    EQUALS = "EQUALS"
    IN_LIST = "IN_LIST"
    USERNAME = "USERNAME"


@dataclass
class SemanticMeasure:
    """DAX measure definition with format, visibility, and type."""

    measure_id: str
    name: str
    dax_expression: str
    format_string: str = "#,##0"
    measure_type: MeasureType = MeasureType.BASE
    is_hidden: bool = False
    description: str = ""

    @property
    def is_calculated(self) -> bool:
        return self.measure_type == MeasureType.CALCULATED

    @property
    def is_kpi(self) -> bool:
        return self.measure_type == MeasureType.KPI

    @property
    def is_visible(self) -> bool:
        return not self.is_hidden


@dataclass
class TableRelationship:
    """Relationship between two semantic tables."""

    relationship_id: str
    from_table: str
    from_column: str
    to_table: str
    to_column: str
    cardinality: RelationshipCardinality = RelationshipCardinality.MANY_TO_ONE
    is_active: bool = True

    @property
    def is_many_to_many(self) -> bool:
        return self.cardinality == RelationshipCardinality.MANY_TO_MANY


@dataclass
class RLSRule:
    """Row-Level Security rule binding a role to a table filter."""

    rule_id: str
    role_name: str
    table_name: str
    column_name: str
    operator: RLSOperator
    filter_value: str

    def evaluate(self, row_value: str, username: Optional[str] = None) -> bool:
        if self.operator == RLSOperator.EQUALS:
            return str(row_value) == self.filter_value
        if self.operator == RLSOperator.IN_LIST:
            allowed = [v.strip() for v in self.filter_value.split(",")]
            return str(row_value) in allowed
        if self.operator == RLSOperator.USERNAME:
            return str(row_value) == (username or "")
        return False


@dataclass
class SemanticTable:
    """Semantic model table bound to a Fabric Lakehouse or Warehouse table."""

    table_id: str
    table_name: str
    source_table: str
    storage_mode: StorageMode = StorageMode.DIRECT_LAKE
    measures: list[SemanticMeasure] = field(default_factory=list)
    columns: list[str] = field(default_factory=list)
    is_date_table: bool = False

    def add_measure(self, measure: SemanticMeasure) -> None:
        self.measures.append(measure)

    def get_visible_measures(self) -> list[SemanticMeasure]:
        return [m for m in self.measures if m.is_visible]

    def get_kpi_measures(self) -> list[SemanticMeasure]:
        return [m for m in self.measures if m.is_kpi]

    @property
    def is_direct_lake(self) -> bool:
        return self.storage_mode == StorageMode.DIRECT_LAKE

    @property
    def measure_count(self) -> int:
        return len(self.measures)


@dataclass
class FabricSemanticModel:
    """Microsoft Fabric semantic model — tables, relationships, RLS, and DirectLake bindings."""

    model_id: str
    model_name: str
    workspace_id: str
    _tables: dict[str, SemanticTable] = field(default_factory=dict)
    _relationships: list[TableRelationship] = field(default_factory=list)
    _rls_rules: list[RLSRule] = field(default_factory=list)

    def register_table(self, table: SemanticTable) -> None:
        self._tables[table.table_name] = table

    def get_table(self, table_name: str) -> Optional[SemanticTable]:
        return self._tables.get(table_name)

    def add_relationship(self, rel: TableRelationship) -> None:
        self._relationships.append(rel)

    def add_rls_rule(self, rule: RLSRule) -> None:
        self._rls_rules.append(rule)

    def get_direct_lake_tables(self) -> list[SemanticTable]:
        return [t for t in self._tables.values() if t.is_direct_lake]

    def get_rls_rules_for_role(self, role_name: str) -> list[RLSRule]:
        return [r for r in self._rls_rules if r.role_name == role_name]

    def get_all_measures(self) -> list[SemanticMeasure]:
        measures = []
        for table in self._tables.values():
            measures.extend(table.measures)
        return measures

    def get_active_relationships(self) -> list[TableRelationship]:
        return [r for r in self._relationships if r.is_active]

    def validate_model(self) -> list[str]:
        errors = []
        table_names = set(self._tables.keys())
        for rel in self._relationships:
            if rel.from_table not in table_names:
                errors.append(
                    f"Relationship {rel.relationship_id}: from_table '{rel.from_table}' not registered"
                )
            if rel.to_table not in table_names:
                errors.append(
                    f"Relationship {rel.relationship_id}: to_table '{rel.to_table}' not registered"
                )
        for rule in self._rls_rules:
            if rule.table_name not in table_names:
                errors.append(
                    f"RLS rule {rule.rule_id}: table '{rule.table_name}' not registered"
                )
        return errors

    def get_model_summary(self) -> dict:
        all_measures = self.get_all_measures()
        return {
            "model_name": self.model_name,
            "total_tables": len(self._tables),
            "direct_lake_tables": len(self.get_direct_lake_tables()),
            "total_measures": len(all_measures),
            "visible_measures": len([m for m in all_measures if m.is_visible]),
            "active_relationships": len(self.get_active_relationships()),
            "rls_roles": len({r.role_name for r in self._rls_rules}),
        }
