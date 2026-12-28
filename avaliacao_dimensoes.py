"""Pontos de atencao nos descartes, por criterio, sem julgamento de adequacao.

Executar: python3 avaliacao_dimensoes.py
Reutiliza os perfis de analise_revisada.py; nao altera os arquivos de entrada.
"""
from pathlib import Path
from datetime import datetime, timezone
import argparse
import gzip
import json
import numpy as np
import pandas as pd
from analise_revisada import classify, Config, RESULTS, numeric, sha256

VERSION = '3.1.0'
INDICATORS = {
 'A01':('DIM_1','PCR positivo registrado'),
 'A02':('DIM_1','Outro metodo direto positivo registrado'),
 'A03':('DIM_1','IgM reagente registrada'),
 'A04':('DIM_1','PRNT reagente registrado'),
 'B01':('DIM_2','Clinica compativel e todos os seis campos laboratoriais explicitamente nao realizados'),
 'B02':('DIM_2','Clinica compativel, sem resultado de exame realizado e informacao laboratorial incompleta'),
 'B03':('DIM_2','Clinica compativel e somente resultados inconclusivos entre os exames com resultado'),
 'B04':('DIM_2','Clinica compativel, sem positivo/reagente, e ao menos um PCR negativo tardio ou IgM negativa precoce'),
 'B05':('DIM_2','Criterio laboratorial sem qualquer resultado positivo ou negativo nos campos selecionados'),
 'B06':('DIM_2','Clinica compativel, resultados negativos sem positivo e sem negativo temporalmente avaliavel em PCR/IgM/PRNT'),
 'Q01':('DIM_3','Combinacao clinica indeterminada'),
 'Q02':('DIM_3','Informacao laboratorial incompleta sem resultado, com clinica compativel/indeterminada ou criterio laboratorial'),
 'Q03':('DIM_3','Resultado de PCR/IgM/PRNT sem datas validas para calcular intervalo'),
 'Q04':('DIM_3','Coleta registrada anterior aos sintomas'),
 'Q05':('DIM_3','Ordem das amostras IgM inconsistente'),
 'Q06':('DIM_3','Data de encerramento ausente ou invalida'),
 'Q07':('DIM_3','Coleta registrada posterior ao encerramento'),
 'Q08':('DIM_3','Resultado laboratorial com codigo nao previsto diferente de zero ou vazio'),
 'Q09':('DIM_3','Data de coleta valida registrada apesar de resultado explicitamente nao realizado'),
}
DIMENSIONS = {
 'DIM_1':'Discordancia entre exame e encerramento',
 'DIM_2':'Compatibilidade clinica e investigacao documentada',
 'DIM_3':'Qualidade da informacao',
 'QUALQUER_PONTO':'Pelo menos um ponto de atencao (uniao sem dupla contagem)',
}

def evaluate(x, cfg=Config()):
    """Uma linha por notificacao. Dimensoes se sobrepoem; uniao usa OR logico."""
    out=x[['NU_ANO','UF','CRITERIO_DESC','CLINICA','PCR_PERFIL','SORO_PERFIL','DESCARTE_REV']].copy()
    r=x[RESULTS]
    performed=r.isin([1,2,3]).any(axis=1)
    definitive=r.isin([1,2]).any(axis=1)
    positive=r.eq(1).any(axis=1)
    negative=r.eq(2).any(axis=1)
    all_not=r.eq(4).all(axis=1)
    some_not=r.eq(4).any(axis=1)
    missing=~r.isin([1,2,3,4]).all(axis=1)
    clinical=x.CLINICA.eq('Compativel')
    out['INVESTIGACAO']=np.select([definitive,performed,all_not,some_not],
        ['E1 Resultado positivo ou negativo','E2 Apenas resultados inconclusivos',
         'E3 Todos explicitamente nao realizados','E4 Sem resultado; nao realizado e informacao incompleta'],
         default='E5 Sem resultado; informacao ausente ou nao interpretavel')
    out['A01']=x.PCR_POS;out['A02']=x.OUTRO_DIRETO_POS
    out['A03']=x.IGM_REAGENTE;out['A04']=x.PRNT_REAGENTE
    out['B01']=clinical&all_not
    out['B02']=clinical&~performed&missing
    out['B03']=clinical&performed&~definitive
    early_igm=(x.RES_CHIKS1.eq(2)&x.DIAS_S1.ge(0)&x.DIAS_S1.lt(cfg.igm_min_dias))|(x.RES_CHIKS2.eq(2)&x.DIAS_S2.ge(0)&x.DIAS_S2.lt(cfg.igm_min_dias))
    out['B04']=clinical&~positive&(x.PCR_NEG_FORA|early_igm)
    out['B05']=x.CRITERIO.eq(1)&~definitive
    out['B06']=clinical&negative&~positive&~(x.PCR_NEG_JANELA|x.IGM_NR_TEMPO|x.PRNT_NEG_TEMPO)
    out['Q01']=x.CLINICA.eq('Indeterminada')
    # Exame ausente nao e defeito por si so em descarte clinico com combinacao nao atendida.
    out['Q02']=~performed&missing&(clinical|x.CLINICA.eq('Indeterminada')|x.CRITERIO.eq(1))
    temporal_pairs=[('RESUL_PCR_','DT_PCR','DIAS_PCR'),('RES_CHIKS1','DT_CHIK_S1','DIAS_S1'),('RES_CHIKS2','DT_CHIK_S2','DIAS_S2'),('RESUL_PRNT','DT_PRNT','DIAS_PRNT')]
    out['Q03']=pd.concat([x[a].isin([1,2,3])&x[c].isna() for a,b,c in temporal_pairs],axis=1).any(axis=1)
    out['Q04']=x.DATA_LAB_ANTERIOR_SINTOMAS
    out['Q05']=x.PAR_ORDEM_INCONSISTENTE
    out['Q06']=x.SEM_DATA_ENCERRAMENTO
    out['Q07']=x.COLETA_POSTERIOR_ENCERRAMENTO
    out['Q08']=pd.concat([x[c+'_STATUS'].eq('Codigo nao previsto') for c in RESULTS],axis=1).any(axis=1)
    # Zero ou outro marcador invalido de data nao demonstra que houve coleta.
    out['Q09']=pd.concat([x[a].eq(4)&x[b].notna() for a,b,c in temporal_pairs],axis=1).any(axis=1)
    for dim in ['DIM_1','DIM_2','DIM_3']:
        out[dim]=out[[k for k,v in INDICATORS.items() if v[0]==dim]].any(axis=1)
    out['QUALQUER_PONTO']=out[['DIM_1','DIM_2','DIM_3']].any(axis=1)
    out['COMBINACAO_DIMENSOES']=(out.DIM_1.astype(int).astype(str)+out.DIM_2.astype(int).astype(str)+out.DIM_3.astype(int).astype(str))
    return out

def run_dimensions(input_path, output_dir, cfg=Config(), chunksize=100000, export_rows=False):
    input_path=Path(input_path).resolve();p=Path(output_dir).resolve();p.mkdir(parents=True,exist_ok=True)
    keys=['NU_ANO','UF','CRITERIO_DESC']; group_parts=[];matrix_parts=[];overlap_parts=[]
    legacy_parts=[];total=excluded=selected=0
    dest=gzip.open(p/'pontos_por_linha.csv.gz','wt',encoding='utf-8',newline='') if export_rows else None
    columns=list(INDICATORS)+list(DIMENSIONS)
    try:
      for raw in pd.read_csv(input_path,sep=';',encoding='utf-8-sig',dtype=str,keep_default_na=False,chunksize=chunksize):
        raw.columns=raw.columns.str.removeprefix('ï»¿').str.removeprefix('\ufeff')
        required=set(RESULTS + ['NU_ANO','CLASSI_FIN','CRITERIO','SG_UF','FEBRE','ARTRALGIA','ARTRITE','DT_SIN_PRI','DT_PCR','DT_CHIK_S1','DT_CHIK_S2','DT_PRNT','DT_ENCERRA'])
        if required.difference(raw.columns):
            raise ValueError(f'Colunas ausentes: {sorted(required.difference(raw.columns))}')
        total+=len(raw);period=numeric(raw.NU_ANO).between(cfg.ano_inicio,cfg.ano_fim)
        excluded+=int((~period).sum());r=raw.loc[period&numeric(raw.CLASSI_FIN).isin([2,5])].copy()
        if r.empty:continue
        r['ORIGINAL_CLASS']=numeric(r.CLASSI_FIN);r['CLASSI_FIN']='5'
        x=classify(r,cfg);a=evaluate(x,cfg);a['LINHA_CSV']=r.index+2;a['CLASSI_FIN_ORIGINAL']=r.ORIGINAL_CLASS
        legacy=a.loc[a.CLASSI_FIN_ORIGINAL.eq(2)]
        if len(legacy):legacy_parts.append(legacy.groupby(keys)[columns].sum().join(legacy.groupby(keys).size().rename('denominador')).reset_index())
        a=a.loc[a.CLASSI_FIN_ORIGINAL.eq(5)].copy()
        if a.empty:continue
        selected+=len(a)
        group_parts.append(a.groupby(keys)[columns].sum().join(a.groupby(keys).size().rename('denominador')).reset_index())
        matrix_keys=keys+['CLINICA','INVESTIGACAO','PCR_PERFIL','SORO_PERFIL']
        matrix_parts.append(a.groupby(matrix_keys).size().rename('n').reset_index())
        overlap_parts.append(a.groupby(keys+['COMBINACAO_DIMENSOES']).size().rename('n').reset_index())
        if export_rows: a.to_csv(dest,index=False,header=(selected==len(a)))
        print(f'Linhas lidas {total:,}; descartados codigo 5 avaliados {selected:,}',flush=True)
    finally:
        if dest is not None: dest.close()
    if not group_parts:raise ValueError('Nenhum descarte com codigo 5 no periodo')
    wide=pd.concat(group_parts).groupby(keys)[columns+['denominador']].sum().reset_index()
    def long_summary(data,groups):
        z=data.groupby(groups)[columns+['denominador']].sum().reset_index()
        z=z.melt(id_vars=groups+['denominador'],value_vars=columns,var_name='indicador',value_name='n')
        z['percentual']=100*z.n/z.denominador
        z['dimensao']=z.indicador.map({k:v[0] for k,v in INDICATORS.items()}|{k:k for k in DIMENSIONS})
        z['descricao']=z.indicador.map({k:v[1] for k,v in INDICATORS.items()}|DIMENSIONS)
        return z.sort_values(groups+['indicador'])
    wide.to_csv(p/'contagens_ano_uf_criterio.csv',index=False,encoding='utf-8-sig')
    for suffix,groups in [('criterio',['CRITERIO_DESC']),('ano_criterio',['NU_ANO','CRITERIO_DESC']),('uf_criterio',['UF','CRITERIO_DESC']),('ano_uf_criterio',keys)]:
        long_summary(wide,groups).to_csv(p/f'pontos_{suffix}.csv',index=False,encoding='utf-8-sig')
    matrix=pd.concat(matrix_parts).groupby(matrix_keys)['n'].sum().reset_index()
    matrix.to_csv(p/'matriz_clinica_exames_ano_uf.csv',index=False,encoding='utf-8-sig')
    matrix.groupby(['CRITERIO_DESC','CLINICA','INVESTIGACAO'])['n'].sum().reset_index().to_csv(p/'matriz_clinica_investigacao.csv',index=False,encoding='utf-8-sig')
    overlap=pd.concat(overlap_parts).groupby(keys+['COMBINACAO_DIMENSOES'])['n'].sum().reset_index()
    overlap.to_csv(p/'sobreposicao_ano_uf.csv',index=False,encoding='utf-8-sig')
    overlap.groupby(['CRITERIO_DESC','COMBINACAO_DIMENSOES'])['n'].sum().reset_index().to_csv(p/'sobreposicao_criterio.csv',index=False,encoding='utf-8-sig')
    # Legado somente como cenario, nunca misturado silenciosamente no principal.
    if not legacy_parts:
        (p/'sensibilidade_legado_criterio.csv').unlink(missing_ok=True)
    if legacy_parts:
        combined=pd.concat([wide,*legacy_parts]).groupby(keys)[columns+['denominador']].sum().reset_index()
        long_summary(combined,['CRITERIO_DESC']).to_csv(p/'sensibilidade_legado_criterio.csv',index=False,encoding='utf-8-sig')
    # Comparabilidade da transicao de 2016: excluir esse ano em um cenario descritivo.
    long_summary(wide.loc[wide.NU_ANO.ge(2017)],['CRITERIO_DESC']).to_csv(p/'sensibilidade_sem_2016.csv',index=False,encoding='utf-8-sig')

    dictionary=pd.DataFrame([{'indicador':k,'dimensao':v[0],'descricao':v[1]} for k,v in INDICATORS.items()])
    dictionary.to_csv(p/'dicionario_indicadores.csv',index=False,encoding='utf-8-sig')
    assert int(wide.denominador.sum())==selected==int(matrix.n.sum())==int(overlap.n.sum())
    assert (wide.QUALQUER_PONTO<=wide.denominador).all()
    assert (wide[['DIM_1','DIM_2','DIM_3']].max(axis=1)<=wide.QUALQUER_PONTO).all()
    assert (wide.QUALQUER_PONTO<=wide[['DIM_1','DIM_2','DIM_3']].sum(axis=1)).all()
    assert selected-int(overlap.loc[overlap.COMBINACAO_DIMENSOES.eq('000'),'n'].sum())==int(wide.QUALQUER_PONTO.sum())
    meta={'versao':VERSION,'executado_utc':datetime.now(timezone.utc).isoformat(),'input_sha256':sha256(input_path),
      'module_sha256':sha256(Path(__file__)),'classificador_sha256':sha256(Path(__file__).with_name('analise_revisada.py')),
      'linhas_lidas':total,'fora_periodo':excluded,'descartados_codigo_5':selected,'config':cfg.__dict__,
      'exames_selecionados':RESULTS,'denominadores':'Todos os descartes codigo 5 em cada estrato, incluindo os sem pontos identificados',
      'unidade':'Notificacao; repeticoes mantidas, como na analise principal anterior',
      'interpretacao':'Pontos de atencao documentais; nao equivalem a erros de descarte. Ausencia de ponto nao prova adequacao.'}
    (p/'manifesto_dimensoes.json').write_text(json.dumps(meta,ensure_ascii=False,indent=2))
    print(long_summary(wide,['CRITERIO_DESC']).query('indicador in @DIMENSIONS').to_string(index=False))
    return meta

if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__);folder=Path(__file__).resolve().parent
    parser.add_argument('--input',type=Path,default=folder/'CHIK_2016_2025.csv')
    parser.add_argument('--output',type=Path,default=folder/'resultados_dimensoes')
    args=parser.parse_args();run_dimensions(args.input,args.output)
