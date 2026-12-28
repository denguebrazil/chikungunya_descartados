import unittest
import pandas as pd
from analise_revisada import classify, RESULTS
from avaliacao_dimensoes import evaluate
def row(**kwargs):
    d=dict(NU_ANO='2020',CLASSI_FIN='5',CRITERIO='1',FEBRE='1',ARTRALGIA='1',ARTRITE='2',
      DT_SIN_PRI='2020-01-01',DT_NOTIFIC='2020-01-02',DT_ENCERRA='2020-03-01',SG_UF='13',
      RESUL_PCR_='',RES_CHIKS1='',RES_CHIKS2='',RESUL_PRNT='',RESUL_VI_N='',IMUNOH_N='')
    d.update(kwargs);return d

class TestDimensions(unittest.TestCase):
    def ev(self,*rows):return evaluate(classify(pd.DataFrame(rows)))
    def test_all_explicit_vs_missing(self):
        explicit=row(**{k:'4' for k in RESULTS},CRITERIO='2')
        incomplete=explicit|{'RESUL_PRNT':''}
        a=self.ev(explicit,incomplete,row(CRITERIO='2'))
        self.assertEqual(a.B01.tolist(),[True,False,False])
        self.assertEqual(a.B02.tolist(),[False,True,True])
        self.assertEqual(a.Q02.tolist(),[False,True,True])
    def test_both_criteria_positive_and_union(self):
        a=self.ev(row(CRITERIO='1',RESUL_PCR_='1'),row(CRITERIO='2',RESUL_PCR_='1'))
        self.assertTrue(a.DIM_1.all());self.assertTrue(a.DIM_3.all())
        self.assertEqual(a.QUALQUER_PONTO.sum(),2)
        self.assertEqual(a.COMBINACAO_DIMENSOES.tolist(),['101','101'])
    def test_positive_does_not_erase_negative_quality(self):
        a=self.ev(row(RESUL_PCR_='1',RES_CHIKS1='1',DT_PCR='2019-12-31'))
        self.assertTrue(a.A01.iloc[0]);self.assertTrue(a.A03.iloc[0]);self.assertTrue(a.Q04.iloc[0])
        self.assertFalse(a.B04.iloc[0]);self.assertEqual(a.QUALQUER_PONTO.sum(),1)
    def test_inconclusive_not_absence(self):
        a=self.ev(row(RESUL_PCR_='3',DT_PCR='2020-01-03'))
        self.assertTrue(a.B03.iloc[0]);self.assertTrue(a.B05.iloc[0])
        self.assertFalse(a.B02.iloc[0]);self.assertFalse(a.Q02.iloc[0])
    def test_laboratory_only_indicator(self):
        a=self.ev(row(CRITERIO='1',FEBRE='2'),row(CRITERIO='2',FEBRE='2'))
        self.assertEqual(a.B05.tolist(),[True,False]);self.assertFalse(a.B02.any())
        self.assertEqual(a.Q02.tolist(),[True,False])
    def test_optional_blanks_not_universal_alarm(self):
        a=self.ev(row(RESUL_PCR_='2',DT_PCR='2020-01-03'))
        self.assertFalse(a.QUALQUER_PONTO.iloc[0])
        self.assertEqual(a.COMBINACAO_DIMENSOES.iloc[0],'000')
    def test_temporal_thresholds_and_redundancy(self):
        a=self.ev(row(RESUL_PCR_='2',DT_PCR='2020-01-10'),row(RESUL_PCR_='2',DT_PCR='2020-01-10',RES_CHIKS1='2',DT_CHIK_S1='2020-01-12'))
        self.assertEqual(a.B04.tolist(),[True,True]);self.assertEqual(a.B06.tolist(),[True,False])
    def test_janela_e_datas(self):
        dias = ['2019-12-31','2020-01-01','2020-01-06','2020-01-07','2020-01-09','2020-01-10','']
        a = self.ev(*(row(RESUL_PCR_='2', DT_PCR=d) for d in dias))
        self.assertEqual(a.B04.tolist(), [False]*5+[True,False])
        self.assertEqual(a.B06.tolist(), [True]+[False]*4+[True,True])
        self.assertEqual(a.Q04.tolist(), [True]+[False]*6)
        self.assertEqual(a.Q03.tolist(), [False]*6+[True])
    def test_unknown_symptom_and_bad_result(self):
        a=self.ev(row(FEBRE='',ARTRALGIA='',ARTRITE='',RESUL_PCR_='5'))
        self.assertTrue(a.Q01.iloc[0]);self.assertTrue(a.Q08.iloc[0]);self.assertFalse(a.B01.iloc[0])
    def test_not_performed_with_date(self):
        a=self.ev(row(RESUL_PCR_='4',DT_PCR='2020-01-02'),row(RESUL_PCR_='4',DT_PCR='0'))
        self.assertEqual(a.Q09.tolist(),[True,False])

if __name__=='__main__':unittest.main()
