# Microsoft Fabric BI Platform POC

BI & Fabric Developer POC demonstrating Microsoft Fabric semantic model design with DirectLake and Power BI integration, RLS role-based security, DAX measure management, and Dataflow Gen2 transformation pipeline orchestration with topological ordering and multi-destination output — built for enterprise Microsoft Fabric BI platform delivery.

## Architecture

```
Microsoft Fabric BI Platform POC
├── semantic/fabric_semantic_model.py  ← Fabric Semantic Model & DirectLake
│   ├── SemanticMeasure                ← DAX measure: Base/Calculated/KPI, format string, visibility
│   ├── SemanticTable                  ← DirectLake/DirectQuery/Import table with measures and columns
│   ├── TableRelationship              ← 1:M / M:M / 1:1 relationships with active flag
│   ├── RLSRule                        ← EQUALS / IN_LIST / USERNAME row-level security evaluation
│   └── FabricSemanticModel            ← Workspace model: DirectLake tables, all measures, RLS, validation
└── dataflows/dataflow_gen2.py        ← Dataflow Gen2 Pipeline Orchestration
    ├── DataflowTransformation         ← Transformation step: FilterRows/RenameColumn/GroupBy/MergeQueries/AddColumn with dependencies
    ├── DataflowOutput                 ← Output destination: Lakehouse/Warehouse/OneLake, refresh schedule, incremental flag
    └── DataflowGen2                   ← Topological transformation ordering, dependency validation, refresh lifecycle, summary
```

## Modules

### `semantic/fabric_semantic_model.py`
Microsoft Fabric semantic model with Power BI DirectLake integration:
- `SemanticMeasure` — DAX measure definition: Base/Calculated/KPI type, format string, hidden/visible flag, `is_calculated` and `is_kpi` properties
- `SemanticTable` — semantic table bound to Fabric Lakehouse/Warehouse source: DirectLake/DirectQuery/Import storage mode, measure management, `get_visible_measures()`, `get_kpi_measures()`, date table flag
- `TableRelationship` — table relationship: 1:M / M:M / M:1 / 1:1 cardinality, active/inactive flag, `is_many_to_many` property
- `RLSRule` — Row-Level Security rule: EQUALS (exact match), IN_LIST (comma-separated values), USERNAME (dynamic user identity) evaluation
- `FabricSemanticModel` — workspace-level model registry: DirectLake table filtering, all-measure enumeration, RLS rules by role, relationship validation (missing tables), model summary

### `dataflows/dataflow_gen2.py`
Fabric Dataflow Gen2 low-code ETL with Power Query transformation pipeline:
- `DataflowTransformation` — transformation step: FilterRows/RenameColumn/AddColumn/GroupBy/MergeQueries/RemoveDuplicates/ChangeType/Sort; `is_aggregation` and `is_join` properties; dependency tracking
- `DataflowOutput` — output destination configuration: Lakehouse/Warehouse/OneLake/AzureSQL; Daily/Hourly/Weekly refresh schedule; incremental vs truncate-on-refresh; `record_refresh()` for row count tracking
- `DataflowGen2` — full pipeline: topological transformation ordering, dependency validation, publish/refresh lifecycle (Draft→Published→Running→Succeeded/Failed), output filtering by destination, summary

## Running Tests

```bash
python -m pytest tests/ -v
```

**56 tests | 2 modules | 100% passing**

Test coverage:
- `test_fabric_semantic_model.py` — 28 tests: SemanticMeasure visibility/type/KPI, SemanticTable DirectLake/visible-measures/KPI-measures/date-table, TableRelationship cardinality/active, RLSRule EQUALS/IN_LIST/USERNAME, FabricSemanticModel register/get/DirectLake-filtering/relationships/RLS/measures/validation/summary
- `test_dataflow_gen2.py` — 28 tests: DataflowTransformation dependencies/aggregation/join, DataflowOutput incremental/truncate/record-refresh, DataflowGen2 publish/refresh-lifecycle/topological-ordering/independent-steps/validate/outputs-by-destination/summary
