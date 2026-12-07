"""Distingue las detenciones antiguas sin cierre y conserva los datos del cierre."""
from alembic import op
import sqlalchemy as sa

revision = "0011_cierre_proceso"
down_revision = "0010_clock_projection"
branch_labels = depends_on = None
table = "PROCESO_FERMENTACION"
index = "idx_cuba_proceso_activo_unico"
legacy = "estado IN ('en_proceso', 'detenida')"


def replace_index(condition):
    op.drop_index(index, table_name=table)
    op.create_index(index, table, ["cuba_id"], unique=True,
                    sqlite_where=sa.text(condition), postgresql_where=sa.text(condition))


def upgrade():
    op.add_column(table, sa.Column("densidad_cierre", sa.Numeric(6, 4)))
    op.add_column(table, sa.Column("brix_final", sa.Numeric(5, 2)))
    op.add_column(table, sa.Column("motivo_cierre", sa.Text()))
    replace_index(legacy + " AND fecha_real_fin IS NULL")


def downgrade():
    # Refuse a rollback that would erase an observation or revert a terminal stop.
    op.execute('CREATE TEMP TABLE mosto_cierre_rollback (n INTEGER CHECK(n=0))')
    op.execute("""INSERT INTO mosto_cierre_rollback SELECT 1 FROM "PROCESO_FERMENTACION"
        WHERE densidad_cierre IS NOT NULL OR brix_final IS NOT NULL OR motivo_cierre IS NOT NULL
        OR (estado='detenida' AND fecha_real_fin IS NOT NULL) LIMIT 1""")
    op.execute('DROP TABLE mosto_cierre_rollback')
    replace_index(legacy)
    for name in ("motivo_cierre", "brix_final", "densidad_cierre"):
        op.drop_column(table, name)
