import r407_engine

def test_r407_blend_and_outputs():
    s={
      'classifica':[(.90,.8,.7,.9,'01-02-03',.7,.8),(.85,.7,.6,.8,'04-05-06',.6,.7)],
      'ac_righe':[{'n':1,'score':.8},{'n':2,'score':.7},{'n':3,'score':.6}],
      'ac':.7,'conv':.6,'accordo':.9,'consenso':.8,'punti':.9,
      'ritardi':{'score':.5},'comuni':3,'ac_disponibile':True,
      'dim06':'01-02-03','dim07':'01-02-03'
    }
    v6={'01-02-03':4000,'04-05-06':1000}
    v7={'01-02-03':4000,'04-05-06':1000}
    out=r407_engine._dettaglio(s,v6,v7)
    assert out['terna']=='01-02-03'
    assert out['ambo'] in ('01-02','01-03','02-03')
    assert out['estratto'] in ('01','02','03')
    assert abs(out['punti']-(.8*.90+.2*1.0))<1e-9
    assert out['metodo_r407']=='80% R406 + 20% V.S. emulato'
