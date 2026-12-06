from datetime import timedelta, datetime, timezone
from sqlalchemy import select, func
import os
from sqlalchemy import create_engine
from sqlalchemy.orm import Session
from app import models as m

codes = ['CU-07','CU-08','CU-09','CU-10','CU-11','CU-12']
notes = [
    'Se revisó el sombrero antes del remontaje de la mañana. Quedó húmedo de manera uniforme.',
    'Durante el relevo se revisó el retorno del remontaje y se dejó constancia del aspecto del mosto.',
    'Se tomó una muestra del centro de la cuba para la cata de seguimiento del turno.',
    'Tras el remontaje se observó una distribución uniforme de los hollejos en la superficie.',
    'Se revisó la evolución aromática de la muestra del turno junto a la del día anterior.',
    'Se inspeccionaron la boca superior y la válvula de muestreo antes del cambio de turno.'
]
prefix = 'Registro simulado · '
def populate(db):
    tanks = db.scalars(select(m.Cuba).where(m.Cuba.bodega_id==9,m.Cuba.codigo.in_(codes)).order_by(m.Cuba.codigo).with_for_update()).all()
    assert [t.codigo for t in tanks]==codes and tanks[0].bodega.nombre=='Bodega Los Aromos'
    author=db.query(m.Usuario.id).join(m.UsuarioBodega).filter(m.UsuarioBodega.bodega_id==9,m.Usuario.nomb_compl=='Administrador General').one()[0]
    processes=db.query(m.ProcesoFermentacion).filter(m.ProcesoFermentacion.cuba_id.in_([t.id for t in tanks])).all()
    existing={(p.cuba_id,p.motivo_cierre) for p in processes}
    existing_notes=set(db.query(m.BitacoraIntervencion.fermentacion_id,m.BitacoraIntervencion.descripcion).filter(m.BitacoraIntervencion.cuba_id.in_([t.id for t in tanks]),m.BitacoraIntervencion.descripcion.startswith(prefix)).all())
    created=[]
    added=0
    def entry(p,when,kind,message):
        nonlocal added
        description=prefix+message
        if (p.id,description) in existing_notes: return
        db.add(m.BitacoraIntervencion(usuario_id=author,cuba_id=p.cuba_id,fermentacion_id=p.id,fecha_registro=when,tipo_intervencion=kind,descripcion=description))
        added+=1
    for i,tank in enumerate(tanks):
        current,=[p for p in processes if p.cuba_id==tank.id and p.abierto]
        for j,prior in enumerate([58,28]):
            start=(current.fecha_inicio-timedelta(days=prior+i%3)).replace(hour=13,minute=15,second=0,microsecond=0)
            finish=start+timedelta(days=10+(i+j)%5,hours=3)
            close=prefix+('Lote histórico A' if j==0 else 'Lote histórico B')+' · '+tank.codigo+'. Descube y traslado del vino al depósito de guarda.'
            if (tank.id,close) in existing: continue
            if any(p.cuba_id==tank.id and p.fecha_inicio<finish and (p.fecha_real_fin is None or p.fecha_real_fin>start) for p in processes):
                raise ValueError('Solapamiento en '+tank.codigo)
            volume=6500+125*i+225*j
            initial=22.8+(i%3)*0.4+j*0.2
            p=m.ProcesoFermentacion(cuba_id=tank.id,perfil_id=current.perfil_id,perfil_snapshot=current.perfil_snapshot,
                volumen_litros=volume,brix_inicial=round(initial,1),brix_final=round(1.1+0.1*((i+j)%4),1),
                estado='finalizada',fecha_inicio=start,creado_en=start,fecha_real_fin=finish,motivo_cierre=close)
            db.add(p)
            db.flush()
            created.append(p.id)
            entry(p,start,'nota',f'Recepción de {volume:,} L de mosto en {tank.codigo}. Se tomó la muestra de ingreso y se abrió el registro del lote.'.replace(',','.'))
            entry(p,start+timedelta(days=2,hours=2),'remontaje','Remontaje de la mañana. Se verificó el retorno del mosto y se humedeció el sombrero.' if j==0 else 'Remontaje del turno de tarde. Se revisaron la bomba y la manguera antes de recoger el equipo.')
            entry(p,start+timedelta(days=5,hours=1),'nota',notes[(i+j)%len(notes)])
            entry(p,finish,'nota','Descube finalizado. Se identificó el lote para guarda y se dejó la cuba lista para lavado.')
        stamp=min(datetime.now(timezone.utc)-timedelta(hours=i+1),current.fecha_inicio+timedelta(days=3,hours=i))
        assert stamp>=current.fecha_inicio
        entry(current,stamp,'nota','Seguimiento de turno en '+tank.codigo+'. '+notes[i])
    return created, added

if __name__ == '__main__':
    url = os.getenv('MOSTO_PROVISION_DATABASE_URL')
    if not url:
        raise SystemExit('Configura MOSTO_PROVISION_DATABASE_URL con la cuenta de aprovisionamiento.')
    engine = create_engine(url, hide_parameters=True, connect_args={'sslmode':'verify-full'})
    with Session(engine) as db, db.begin():
        created, added = populate(db)
    print(f'Fermentaciones agregadas: {len(created)}. Entradas agregadas: {added}.')
