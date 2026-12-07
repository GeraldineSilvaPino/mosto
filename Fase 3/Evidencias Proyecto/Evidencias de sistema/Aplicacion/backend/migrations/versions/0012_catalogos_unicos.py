"""Evita referencias repetidas incluso con marca o versión de hardware vacía."""
from alembic import op
import sqlalchemy as sa

revision = "0012_catalogos_unicos"
down_revision = "0011_cierre_proceso"
branch_labels = depends_on = None

indices = [
    ("TIPO_MATERIAL_CUBA", "uq_material_nombre_normalizado", ["lower(nombre)"]),
    ("CEPA", "uq_cepa_variedad_normalizada", ["lower(nombre_variedad)"]),
    ("MODELO_DISPOSITIVO", "uq_modelo_identidad_normalizada", [
        "lower(coalesce(marca, ''))", "lower(modelo)",
        "lower(coalesce(version_hardware, ''))"]),
]


def upgrade():
    if not op.get_context().as_sql:
        for tabla, _, expresiones in indices:
            clave = ", ".join(expresiones)
            repetido = op.get_bind().execute(sa.text(
                f'SELECT min(id), max(id) FROM "{tabla}" GROUP BY {clave} HAVING count(*) > 1 LIMIT 1'
            )).first()
            if repetido:
                raise RuntimeError(f"Entradas duplicadas en {tabla} (IDs {repetido[0]} y {repetido[1]}). "
                                   "Revisar sus referencias antes de migrar los catálogos.")
    for tabla, nombre, expresiones in indices:
        op.create_index(nombre, tabla, [sa.text(expr) for expr in expresiones], unique=True)


def downgrade():
    for tabla, nombre, _ in reversed(indices):
        op.drop_index(nombre, table_name=tabla)
