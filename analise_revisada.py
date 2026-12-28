"""Perfis laboratoriais e clínicos auxiliares para avaliacao_dimensoes."""
from dataclasses import dataclass
import hashlib
import numpy as np
import pandas as pd

@dataclass(frozen=True)
class Config:
    ano_inicio: int = 2016
    ano_fim: int = 2025
    pcr_max_dias: int = 8
    igm_min_dias: int = 6
    intervalo_par_min: int = 15

RESULTS = ['RESUL_PCR_', 'RES_CHIKS1', 'RES_CHIKS2', 'RESUL_PRNT', 'RESUL_VI_N', 'IMUNOH_N']
DATES = ['DT_NOTIFIC','DT_SIN_PRI','DT_PCR','DT_CHIK_S1','DT_CHIK_S2','DT_PRNT','DT_ENCERRA']
NUMBERS = ['NU_ANO','CLASSI_FIN','CRITERIO','FEBRE','ARTRALGIA','ARTRITE','SG_UF','SG_UF_NOT','EVOLUCAO'] + RESULTS
UFS = dict(zip([11,12,13,14,15,16,17,21,22,23,24,25,26,27,28,29,31,32,33,35,41,42,43,50,51,52,53],
               'RO AC AM RR PA AP TO MA PI CE RN PB PE AL SE BA MG ES RJ SP PR SC RS MS MT GO DF'.split()))
REGIONS = {uf: reg for reg, ufs in {'Norte':'RO AC AM RR PA AP TO','Nordeste':'MA PI CE RN PB PE AL SE BA',
           'Sudeste':'MG ES RJ SP','Sul':'PR SC RS','Centro-Oeste':'MS MT GO DF'}.items() for uf in ufs.split()}
LABELS = {
 'D1':'Descarte com PCR positivo registrado',
 'D2':'Descarte com outro metodo direto positivo registrado',
 'D3':'Descarte com IgM ou PRNT reagente registrado',
 'D4':'Descarte com duas IgM nao reagentes temporalmente avaliaveis ou PRNT nao reagente',
 'D5':'Descarte com evidencia negativa parcial temporalmente avaliavel',
 'D6':'Descarte clinico sem a combinacao clinica operacional documentada',
 'D7':'Descarte sem evidencia suficiente nas variaveis selecionadas',
 'S01':'Mudanca IgM nao reagente para reagente com sequencia temporal definida',
 'S02':'IgM reagente e nao reagente sem sequencia temporal definida para mudanca',
 'S03':'IgM reagente com coleta a partir do limite minimo',
 'S04':'IgM reagente sem coleta temporalmente sustentada',
 'S05':'Duas IgM nao reagentes com temporalidade definida',
 'S06':'Duas IgM nao reagentes sem temporalidade suficiente',
 'S07':'IgM inconclusiva sem resultado reagente',
 'S08':'IgM nao reagente com coleta a partir do limite minimo',
 'S09':'IgM nao reagente sem coleta temporalmente sustentada',
 'S10':'Duas IgM explicitamente nao realizadas',
 'S11':'Sem resultado IgM interpretavel registrado',
 'C1':'Confirmado com PCR positivo registrado',
 'C2':'Confirmado com outro metodo direto positivo registrado',
 'C3':'Confirmado com IgM reagente sem metodo direto positivo registrado',
 'C4':'Confirmado com PRNT reagente sem IgM ou metodo direto positivo registrado',
 'C5':'Confirmado sem resultado positivo nos metodos selecionados',
}

def numeric(s):
    return pd.to_numeric(s, errors='coerce').astype('float64')

def result_status(s):
    """Preserva zero, branco, codigo invalido e nao realizado como estados distintos."""
    raw = s.astype('string').fillna('').str.strip()
    n = numeric(raw)
    return pd.Series(np.select([raw.eq(''), n.eq(0), n.eq(1), n.eq(2), n.eq(3), n.eq(4)],
      ['Ausente','Zero nao documentado','Positivo ou reagente','Negativo ou nao reagente','Inconclusivo','Nao realizado'],
      default='Codigo nao previsto'), index=s.index)

def parse_dates(s):
    """Aceita ISO e dd/mm/aaaa explicitamente; nunca infere mes/dia silenciosamente."""
    raw = s.astype('string').fillna('').str.strip()
    out = pd.to_datetime(raw, format='%Y-%m-%d', errors='coerce')
    for fmt in ['%d/%m/%Y','%Y-%m-%d %H:%M:%S']:
        missing = out.isna() & raw.ne('')
        out.loc[missing] = pd.to_datetime(raw.loc[missing], format=fmt, errors='coerce')
    return out

def classify(raw, cfg=Config()):
    """Funcao pura. Condicoes exclusivas por prioridade; nao altera dados de entrada."""
    d = raw.copy()
    for col in set(NUMBERS + DATES):
        if col not in d: d[col] = ''
    x = pd.DataFrame(index=d.index)
    for c in NUMBERS: x[c] = numeric(d[c])
    for c in RESULTS: x[c+'_STATUS'] = result_status(d[c])
    for c in DATES:
        x[c] = parse_dates(d[c])
        x[c+'_INVALIDA'] = d[c].astype('string').fillna('').str.strip().ne('') & x[c].isna()
    x['FINAL'] = np.select([x.CLASSI_FIN.eq(5),x.CLASSI_FIN.eq(13),x.CLASSI_FIN.eq(8),
        x.CLASSI_FIN.isna() | x.CLASSI_FIN.eq(0)], ['Descartado','Confirmado chikungunya','Inconclusivo registrado','Sem classificacao definida'],
        default='Outro codigo nao harmonizado')
    x['CRITERIO_DESC'] = x.CRITERIO.map({1:'Laboratorial',2:'Clinico-epidemiologico',3:'Em investigacao',0:'Zero nao documentado'}).fillna('Ausente ou nao previsto')
    x['UF'] = x.SG_UF.map(UFS).fillna('Nao identificada')
    x['REGIAO'] = x.UF.map(REGIONS).fillna('Nao identificada')
    yes = x.FEBRE.eq(1) & (x.ARTRALGIA.eq(1)|x.ARTRITE.eq(1))
    no = x.FEBRE.eq(2) | (x.ARTRALGIA.eq(2)&x.ARTRITE.eq(2))
    x['CLINICA'] = np.select([yes,no],['Compativel','Nao atende combinacao'],default='Indeterminada')
    for short,col in [('PCR','DT_PCR'),('S1','DT_CHIK_S1'),('S2','DT_CHIK_S2'),('PRNT','DT_PRNT')]:
        x['DIAS_'+short] = (x[col]-x.DT_SIN_PRI).dt.days
        days=x['DIAS_'+short]
        x['TEMPO_'+short]=np.select([days.isna(),days.lt(0),days.le(5),days.le(8),days.le(14),days.le(45),days.le(90)],
            ['Nao avaliavel','Anterior aos sintomas','0 a 5','6 a 8','9 a 14','15 a 45','46 a 90'],default='Acima de 90')
    x['INTERVALO_S1_S2'] = (x.DT_CHIK_S2-x.DT_CHIK_S1).dt.days
    x['PCR_POS'] = x.RESUL_PCR_.eq(1)
    x['PCR_NEG_JANELA'] = x.RESUL_PCR_.eq(2) & x.DIAS_PCR.between(0,cfg.pcr_max_dias)
    x['PCR_NEG_FORA'] = x.RESUL_PCR_.eq(2) & x.DIAS_PCR.gt(cfg.pcr_max_dias)
    x['PCR_PERFIL'] = np.select([x.PCR_POS,x.PCR_NEG_JANELA,x.PCR_NEG_FORA,x.RESUL_PCR_.eq(2),x.RESUL_PCR_.eq(3),x.RESUL_PCR_.eq(4)],
       ['Positivo registrado','Negativo na janela','Negativo apos janela','Negativo com tempo nao avaliavel','Inconclusivo','Nao realizado'],default='Sem resultado interpretavel')
    x['OUTRO_DIRETO_POS'] = x.RESUL_VI_N.eq(1)|x.IMUNOH_N.eq(1)
    x['IGM_REAGENTE'] = x.RES_CHIKS1.eq(1)|x.RES_CHIKS2.eq(1)
    x['PRNT_REAGENTE'] = x.RESUL_PRNT.eq(1)
    x['PRNT_NEG_TEMPO'] = x.RESUL_PRNT.eq(2)&x.DIAS_PRNT.ge(cfg.igm_min_dias)
    x['IGM_REAGENTE_TEMPO'] = (x.RES_CHIKS1.eq(1)&x.DIAS_S1.ge(cfg.igm_min_dias))|(x.RES_CHIKS2.eq(1)&x.DIAS_S2.ge(cfg.igm_min_dias))
    x['IGM_NR_TEMPO'] = (x.RES_CHIKS1.eq(2)&x.DIAS_S1.ge(cfg.igm_min_dias))|(x.RES_CHIKS2.eq(2)&x.DIAS_S2.ge(cfg.igm_min_dias))
    x['IGM_PAR_NR_TEMPO'] = x.RES_CHIKS1.eq(2)&x.RES_CHIKS2.eq(2)&x.DIAS_S1.ge(cfg.igm_min_dias)&x.DIAS_S2.ge(15)&x.INTERVALO_S1_S2.ge(cfg.intervalo_par_min)
    seq = x.RES_CHIKS1.eq(2)&x.RES_CHIKS2.eq(1)&x.DIAS_S1.ge(0)&x.DIAS_S2.ge(cfg.igm_min_dias)&x.INTERVALO_S1_S2.ge(cfg.intervalo_par_min)
    mixed = x.IGM_REAGENTE & (x.RES_CHIKS1.eq(2)|x.RES_CHIKS2.eq(2))
    x['SORO_PERFIL'] = np.select([seq,mixed,x.IGM_REAGENTE_TEMPO,x.IGM_REAGENTE,x.IGM_PAR_NR_TEMPO,
        x.RES_CHIKS1.eq(2)&x.RES_CHIKS2.eq(2), x.RES_CHIKS1.eq(3)|x.RES_CHIKS2.eq(3),x.IGM_NR_TEMPO,
        x.RES_CHIKS1.eq(2)|x.RES_CHIKS2.eq(2), x.RES_CHIKS1.eq(4)&x.RES_CHIKS2.eq(4)],
        ['S01','S02','S03','S04','S05','S06','S07','S08','S09','S10'],default='S11')
    x['PRNT_PERFIL'] = np.select([x.PRNT_REAGENTE,x.PRNT_NEG_TEMPO,x.RESUL_PRNT.eq(2)],
       ['Reagente registrado','Nao reagente com tempo avaliavel','Nao reagente sem tempo avaliavel'],default=x.RESUL_PRNT_STATUS)
    # Hierarquia de evidencia documental, NAO uma hierarquia de diagnosticos verdadeiros.
    x['DESCARTE_REV'] = np.select([x.PCR_POS,x.OUTRO_DIRETO_POS,x.IGM_REAGENTE|x.PRNT_REAGENTE,
        x.IGM_PAR_NR_TEMPO|x.PRNT_NEG_TEMPO,x.PCR_NEG_JANELA|x.IGM_NR_TEMPO,
        x.CRITERIO.eq(2)&x.CLINICA.eq('Nao atende combinacao')], ['D1','D2','D3','D4','D5','D6'],default='D7')
    x.loc[~x.CLASSI_FIN.eq(5),'DESCARTE_REV']='Nao se aplica'
    x['CONFIRMACAO_REV'] = np.select([x.PCR_POS,x.OUTRO_DIRETO_POS,x.IGM_REAGENTE,x.PRNT_REAGENTE],['C1','C2','C3','C4'],default='C5')
    x.loc[~x.CLASSI_FIN.eq(13),'CONFIRMACAO_REV']='Nao se aplica'
    x['SORO_VS_FINAL'] = np.select([x.CLASSI_FIN.eq(5)&x.IGM_REAGENTE,x.CLASSI_FIN.eq(5)&x.IGM_PAR_NR_TEMPO,
        x.CLASSI_FIN.eq(13)&x.IGM_REAGENTE,x.CLASSI_FIN.eq(13)&x.IGM_PAR_NR_TEMPO],
       ['Descarte com IgM reagente: revisar','Descarte com duas IgM nao reagentes temporalmente avaliaveis',
        'Confirmacao com IgM reagente registrada','Confirmacao com duas IgM nao reagentes: contextualizar'],default='Sem concordancia sorologica conclusiva')
    x['IGM_SEM_DIRETO_POS'] = x.IGM_REAGENTE & ~x.PCR_POS & ~x.OUTRO_DIRETO_POS
    x['PCR_NEG_IGM_REAGENTE'] = x.RESUL_PCR_.eq(2)&x.IGM_REAGENTE
    x['PCR_POS_PAR_IGM_NR'] = x.PCR_POS&x.IGM_PAR_NR_TEMPO
    x['SEM_DATA_ENCERRAMENTO'] = x.DT_ENCERRA.isna()
    x['COLETA_POSTERIOR_ENCERRAMENTO'] = pd.concat([x[c].gt(x.DT_ENCERRA) for c in ['DT_PCR','DT_CHIK_S1','DT_CHIK_S2','DT_PRNT']],axis=1).any(axis=1)
    x['DATA_LAB_ANTERIOR_SINTOMAS'] = x[['DIAS_PCR','DIAS_S1','DIAS_S2','DIAS_PRNT']].lt(0).any(axis=1)
    x['SORO_MAIS_90_DIAS'] = (x.DIAS_S1.gt(90)&x.RES_CHIKS1.isin([1,2,3]))|(x.DIAS_S2.gt(90)&x.RES_CHIKS2.isin([1,2,3]))
    x['PAR_ORDEM_INCONSISTENTE'] = x.INTERVALO_S1_S2.le(0)&x.RES_CHIKS1.isin([1,2,3])&x.RES_CHIKS2.isin([1,2,3])
    x['OBITO_REGISTRADO'] = x.EVOLUCAO.isin([2,3,4])
    return x

def sha256(path):
    h=hashlib.sha256()
    with open(path,'rb') as f:
        for chunk in iter(lambda:f.read(8*1024*1024),b''):h.update(chunk)
    return h.hexdigest()

