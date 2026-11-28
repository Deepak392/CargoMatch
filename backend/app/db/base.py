from sqlalchemy import MetaData, Table, Column, Text, Boolean, ForeignKey, DateTime
metadata = MetaData()
source = Table("data_source", metadata, Column("source_id", Text, primary_key=True), Column("source_type", Text, nullable=False), Column("title", Text, nullable=False), Column("url", Text), Column("collected_at", DateTime(timezone=True), nullable=False), Column("usage_basis", Text, nullable=False))
for name in ("cargo_category", "handling_capability", "vehicle_category"):
    extra = [Column("in_scope", Boolean, nullable=False)] if name == "cargo_category" else []
    Table(name, metadata, Column("code", Text, primary_key=True), Column("label", Text, nullable=False), Column("description", Text), *extra)
