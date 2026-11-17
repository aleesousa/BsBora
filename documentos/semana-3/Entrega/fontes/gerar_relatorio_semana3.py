"""Gera o relatório em 7 páginas: capa, sumário e cinco páginas de conteúdo.

Recalcula as evidências sem executar modelos nem consultar serviços remotos.

Da raiz do projeto: .venv/Scripts/python.exe documentos/semana-3/Entrega/fontes/gerar_relatorio_semana3.py
Dependências de publicação: reportlab e pymupdf. Arial é usado quando disponível.
"""
from __future__ import annotations

import csv
import hashlib
import json
import math
import shutil
import statistics as stats
import sys
from collections import Counter
from pathlib import Path
from xml.sax.saxutils import escape

ROOT = Path(__file__).resolve().parents[4]
BASE = ROOT / 'documentos/semana-3'
DELIVERY = BASE / 'Entrega'
TMP = ROOT / 'tmp/pdfs/semana3'
OUTPUT = ROOT / 'output/pdf/BsBora_Semana_3.pdf'
sys.path.insert(0, str(ROOT))
from backend.experiments.calculate_metrics import rouge_1_f1, rouge_l_f1, cosine_similarity_text
from reportlab.lib import colors
from reportlab.lib.enums import TA_CENTER, TA_LEFT
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.platypus import (SimpleDocTemplate, Paragraph, Spacer, Table, TableStyle,
                                PageBreak, Image, Flowable, KeepTogether)

for p in [TMP, OUTPUT.parent, DELIVERY / 'evidencias']:
    p.mkdir(parents=True, exist_ok=True)

IDS = {
    'E1': ['1794335514_9403b1', '1794336268_e2011e'],
    'E2': ['1794341646_450470'],
    'E3': ['1794484853_d38fde', '1794485338_01a664'],
    'E4': ['1794486371_eaa878'],
    'E5': ['1794492576_8b228a'],
    'E6': ['1794493372_18c66b'],
}
NAMES = {'E1': 'Qwen 8B anterior', 'E2': 'Qwen 8B, K=5', 'E3': 'Qwen 3B anterior',
         'E4': 'Llama 3B anterior', 'E5': 'Qwen 8B validado', 'E6': 'Qwen 3B validado'}
MODELS = {'E1':'qwen3:8b','E2':'qwen3:8b','E3':'qwen2.5:3b','E4':'llama3.2:3b',
          'E5':'qwen3:8b','E6':'qwen2.5:3b'}
TYPE_NAMES = {'fatos_locais':'Fatos locais','restricoes_combinadas':'Restrições combinadas',
              'informacao_ausente':'Informação ausente','local_fora_catalogo':'Fora do catálogo'}
RUNS = {}
DUPLICATES = []
for p in sorted(BASE.rglob('experimento_*.json')):
    if DELIVERY in p.parents:
        continue
    d = json.loads(p.read_text(encoding='utf-8'))
    eid = d['experiment_id']
    if eid in RUNS:
        assert p.read_bytes() == RUNS[eid][0].read_bytes(), f'ID duplicado divergente: {eid}'
        DUPLICATES.append(str(p.relative_to(ROOT)).replace('\\','/'))
    else:
        RUNS[eid] = (p,d)

GT_PATH = BASE / 'experimento2-3b/perguntas_experimento.json'
GT_LOCAL_HASH = hashlib.sha256(GT_PATH.read_bytes()).hexdigest()
GT_HASH = hashlib.sha256(GT_PATH.read_bytes().replace(b'\r\n',b'\n')).hexdigest()
assert GT_HASH == 'f56735013156fb8669e33b3179c484efad7fcf3c4b6a90298cba0354831970ff'
qd = json.loads(GT_PATH.read_text(encoding='utf-8'))
QUESTIONS = qd if isinstance(qd,list) else qd['questions']
GT = {q['id']:q for q in QUESTIONS}

def percentile(v, p=.95):
    v=sorted(v); x=(len(v)-1)*p; lo=int(x)
    return v[lo]+(v[min(lo+1,len(v)-1)]-v[lo])*(x-lo)

def evaluate(records):
    out={}
    for mode,key in [('A','mode_a_no_rag'),('B','mode_b_rag')]:
        vals=[r[key] for r in records]; ok=[v for v in vals if v['status']=='ok']
        lat=[v['total_elapsed_ms']/1000 for v in ok]
        m={'n':len(vals),'ok':len(ok),'empty':sum(not v.get('response_text','').strip() for v in vals),
           'median':stats.median(lat),'mean':stats.mean(lat),'p95':percentile(lat),
           'max':max(lat),'le5':sum(t<=5 for t in lat)}
        for label,func in [('r1',rouge_1_f1),('rl',rouge_l_f1),('cos',cosine_similarity_text)]:
            m[label]=round(stats.mean(func(GT[r['question_id']]['ground_truth']['expected_answer'],
                                          r[key].get('response_text','')) for r in records),4)
            if mode=='B' and any('raw_response_text' in v for v in vals):
                m[label+'_raw']=round(stats.mean(func(GT[r['question_id']]['ground_truth']['expected_answer'],
                         r[key].get('raw_response_text') or '') for r in records),4)
        if mode=='B':
            eligible=[r for r in records if GT[r['question_id']]['ground_truth'].get('expected_tours')]
            m['hit_n']=len(eligible)
            m['hit']=sum(any(x['codigo'] in GT[r['question_id']]['ground_truth']['expected_tours']
                            for x in r[key]['retrieval']['matches']) for r in eligible)
            m['median_retrieval']=stats.median(v['retrieval']['elapsed_ms']/1000 for v in ok)
            m['median_model']=stats.median(v['model_elapsed_ms']/1000 for v in ok)
            m['actions']=dict(Counter((v.get('grounding') or {}).get('action','unrecorded') for v in vals))
        out[mode]=m
    return out

RECORDS={c:[r for eid in ids for r in RUNS['exp_'+eid][1]['records']] for c,ids in IDS.items()}
METRICS={c:evaluate(rs) for c,rs in RECORDS.items()}
FINAL={c:evaluate([r for r in rs if r['question']['group']=='avaliacao_final']) for c,rs in RECORDS.items()}
BY_TYPE={t:evaluate([r for r in RECORDS['E6'] if r['question']['type']==t]) for t in TYPE_NAMES}
assert len(RUNS)==12 and len(DUPLICATES)==4
assert sum(len(d['records']) for p,d in RUNS.values() if not d['configuration']['mock'])==191
for c in IDS:
    assert len(RECORDS[c])==30 and len({r['question_id'] for r in RECORDS[c]})==30
assert METRICS['E6']['B']['le5']==22 and METRICS['E5']['B']['ok']==29

INVENTORY=[]
for eid,(p,d) in sorted(RUNS.items()):
    INVENTORY.append({'experiment_id':eid,'path':str(p.relative_to(ROOT)).replace('\\','/'),
        'sha256':hashlib.sha256(p.read_bytes()).hexdigest(),'created_at':d['created_at'],
        'n_questions':len(d['records']),'configuration':d['configuration']})
SUMMARY={'reference_date':'2026-11-13','scope':'Reanálise local; sem novas inferências ou acesso ao Supabase',
         'ground_truth_sha256_lf':GT_HASH,'ground_truth_local_bytes_sha256':GT_LOCAL_HASH,
         'latency_unit':'seconds','p95_method':'interpolação linear: índice (n-1)*0.95, somente status ok',
         'batteries':METRICS,'final20':FINAL,'e6_by_type':BY_TYPE,'inventory':INVENTORY,
         'duplicate_copies_excluded':DUPLICATES}
(DELIVERY/'evidencias/resumo_recalculado.json').write_text(json.dumps(SUMMARY,ensure_ascii=False,indent=2),encoding='utf-8')
with (DELIVERY/'evidencias/metricas_consolidadas.csv').open('w',encoding='utf-8-sig',newline='') as f:
    rows=[dict(experimento=c,modelo=MODELS[c],modo=mode,**{k:v for k,v in m.items() if k!='actions'})
          for c in IDS for mode,m in METRICS[c].items()]
    fields=list(dict.fromkeys(k for r in rows for k in r))
    w=csv.DictWriter(f,fieldnames=fields); w.writeheader();w.writerows(rows)
with (DELIVERY/'evidencias/inventario_execucoes.csv').open('w',encoding='utf-8-sig',newline='') as f:
    w=csv.DictWriter(f,fieldnames=['experiment_id','path','sha256','created_at','n_questions','mock','model'])
    w.writeheader()
    for r in INVENTORY:
        w.writerow({**{k:r[k] for k in ['experiment_id','path','sha256','created_at','n_questions']},
                    'mock':r['configuration']['mock'],'model':r['configuration']['model']})
with (DELIVERY/'evidencias/metricas_por_pergunta.csv').open('w',encoding='utf-8-sig',newline='') as f:
    rows=[]
    for c,rs in RECORDS.items():
        for r in rs:
            q=GT[r['question_id']];a=r['mode_a_no_rag'];b=r['mode_b_rag'];gt=q['ground_truth']
            row={'bateria':c,'id_pergunta':q['id'],'grupo':q['group'],'tipo':q['type'],
                 'pergunta':q['question'],'gabarito':gt['expected_answer'],
                 'status_sem_rag':a['status'],'status_com_rag':b['status'],
                 'resposta_sem_rag':a.get('response_text',''),'resposta_com_rag':b.get('response_text',''),
                 'rascunho_com_rag':b.get('raw_response_text') or '',
                 'latencia_sem_rag_s':a['total_elapsed_ms']/1000,'latencia_com_rag_s':b['total_elapsed_ms']/1000}
            for label,func in [('rouge1',rouge_1_f1),('rougel',rouge_l_f1),('cosseno',cosine_similarity_text)]:
                for mode,v in [('sem_rag',a),('com_rag',b)]:
                    row[label+'_'+mode]=func(gt['expected_answer'],v.get('response_text',''))
            expected=gt.get('expected_tours',[])
            row['hit_at_k']=any(x['codigo'] in expected for x in b['retrieval']['matches']) if expected else 'NA'
            rows.append(row)
    w=csv.DictWriter(f,fieldnames=list(rows[0]));w.writeheader();w.writerows(rows)

NAVY=colors.HexColor('#1B1942'); TEAL=colors.HexColor('#008899')
INK=colors.HexColor('#202B3A'); MUTED=colors.HexColor('#667286')
PALE=colors.HexColor('#EFF5F7'); LINE=colors.HexColor('#D8E2E9')
LIGHT=colors.HexColor('#E7F3F4')
font_dir=Path('C:/Windows/Fonts')
if (font_dir/'arial.ttf').exists():
    for n,fn in [('Body','arial.ttf'),('Bold','arialbd.ttf'),('Italic','ariali.ttf')]:
        pdfmetrics.registerFont(TTFont(n,str(font_dir/fn)))
    pdfmetrics.registerFontFamily('Body',normal='Body',bold='Bold',italic='Italic',boldItalic='Bold')
else:
    # Nomes padrão são uma alternativa para reproduzir o PDF em outro sistema.
    from reportlab.pdfbase.pdfmetrics import Font
    for n,fn in [('Body','Helvetica'),('Bold','Helvetica-Bold'),('Italic','Helvetica-Oblique')]:
        pdfmetrics.registerFont(Font(n,fn,'WinAnsiEncoding'))
    pdfmetrics.registerFontFamily('Body',normal='Body',bold='Bold',italic='Italic',boldItalic='Bold')

ST={
 'body':ParagraphStyle('body',fontName='Body',fontSize=9.6,leading=13.1,textColor=INK,spaceAfter=7.5),
 'small':ParagraphStyle('small',fontName='Body',fontSize=8.6,leading=11.7,textColor=INK,spaceAfter=5.5),
 'tiny':ParagraphStyle('tiny',fontName='Body',fontSize=7.6,leading=10.2,textColor=MUTED,spaceAfter=4),
 'h1':ParagraphStyle('h1',fontName='Bold',fontSize=15.6,leading=19.6,textColor=NAVY,spaceAfter=12),
 'h2':ParagraphStyle('h2',fontName='Bold',fontSize=11.7,leading=15,textColor=NAVY,spaceBefore=7,spaceAfter=7),
 'cell':ParagraphStyle('cell',fontName='Body',fontSize=8.2,leading=10.8,textColor=INK),
 'head':ParagraphStyle('head',fontName='Bold',fontSize=8.2,leading=10.8,textColor=NAVY),
 'quote':ParagraphStyle('quote',fontName='Body',fontSize=9.4,leading=13.1,textColor=INK),
 'cover':ParagraphStyle('cover',fontName='Bold',fontSize=22,leading=28,textColor=NAVY,alignment=TA_CENTER),
}
W,H=A4; M=55; CW=W-2*M
STORY=[]; MD=[]; SECTIONS=[]; PAGE_SECTIONS={}; CURRENT=''

def fnum(v,n=2):return f'{v:.{n}f}'.replace('.',',')
def clean(text):return str(text).replace('−','-').replace('–','-').replace('—','-').replace('\u2011','-')
def esc(v):return escape(str(v)).replace('\n','<br/>')
def para(text,style='body',record=True):
    text=clean(text)
    STORY.append(Paragraph(text,ST[style]))
    if record:MD.append(text.replace('<b>','**').replace('</b>','**').replace('<br/>','\n')+'\n')
def heading(text):
    text=clean(text)
    STORY.append(Paragraph(text,ST['h2']));MD.append('### '+text+'\n')
def callout(text):
    text=clean(text)
    t=Table([[Paragraph(text,ST['quote'])]],colWidths=[CW])
    t.setStyle(TableStyle([('BACKGROUND',(0,0),(-1,-1),LIGHT),('BOX',(0,0),(-1,-1),.5,LINE),
      ('LINEBEFORE',(0,0),(0,-1),2,TEAL),('LEFTPADDING',(0,0),(-1,-1),10),('RIGHTPADDING',(0,0),(-1,-1),10),
      ('TOPPADDING',(0,0),(-1,-1),9),('BOTTOMPADDING',(0,0),(-1,-1),9)]))
    STORY.extend([t,Spacer(1,9)]);MD.append('> '+text+'\n')
def table(headers,rows,widths=None,small=False):
    widths=[CW*x/sum(widths) for x in widths] if widths else [CW/len(headers)]*len(headers)
    data=[[Paragraph(clean(x),ST['head']) for x in headers]]+[
       [Paragraph(clean(x),ST['tiny'] if small else ST['cell']) for x in r] for r in rows]
    t=Table(data,colWidths=widths,repeatRows=1,hAlign='LEFT')
    t.setStyle(TableStyle([('BACKGROUND',(0,0),(-1,0),PALE),('VALIGN',(0,0),(-1,-1),'TOP'),
      ('LINEBELOW',(0,0),(-1,0),1,TEAL),('LINEBELOW',(0,1),(-1,-1),.4,LINE),
      ('ROWBACKGROUNDS',(0,1),(-1,-1),[colors.white,colors.HexColor('#F8FAFB')]),
      ('LEFTPADDING',(0,0),(-1,-1),6),('RIGHTPADDING',(0,0),(-1,-1),6),
      ('TOPPADDING',(0,0),(-1,-1),7 if not small else 5),('BOTTOMPADDING',(0,0),(-1,-1),7 if not small else 5)]))
    STORY.extend([t,Spacer(1,9)])
    MD.append('| '+' | '.join(headers)+' |\n| '+' | '.join('---' for _ in headers)+' |')
    MD.extend('| '+' | '.join(str(x).replace('<br/>','; ') for x in r)+' |' for r in rows);MD.append('')
def bullets(items):
    for txt in items:
        para('• '+txt)
def source(text):para('Fontes: '+text,'tiny')
def page(num,title):
    global CURRENT
    STORY.append(PageBreak());CURRENT=title
    anchor='sec'+str(num);SECTIONS.append((num,title,anchor))
    STORY.append(Paragraph(f'<a name="{anchor}"/>{num}. {title}',ST['h1']))
    MD.append('\n## '+str(num)+'. '+title+'\n')
def record(c,qid):return next(r for r in RECORDS[c] if r['question_id']==qid)

class BarChart(Flowable):
    def __init__(self,values,title,maximum=35,suffix=' s'):
        Flowable.__init__(self);self.values=values;self.title=title;self.maximum=maximum;self.suffix=suffix
        self.width=CW;self.height=40+len(values)*25
    def draw(self):
        c=self.canv;c.setFillColor(NAVY);c.setFont('Bold',9.5);c.drawString(0,self.height-11,self.title)
        x0=134;barw=CW-x0-50
        for idx,(label,value) in enumerate(self.values):
            y=self.height-38-idx*25
            c.setFillColor(INK);c.setFont('Body',8.5);c.drawString(0,y+3,label)
            c.setFillColor(PALE);c.rect(x0,y,barw,12,fill=1,stroke=0)
            c.setFillColor(TEAL if label.startswith('E6') else NAVY)
            c.rect(x0,y,barw*value/self.maximum,12,fill=1,stroke=0)
            c.setFillColor(INK);c.drawString(x0+barw+6,y+2,fnum(value)+self.suffix)
        if self.suffix==' s':
            xx=x0+barw*5/self.maximum;c.setDash(2,2);c.setStrokeColor(TEAL)
            c.line(xx,14,xx,self.height-24);c.setDash()
            c.setFont('Body',7);c.setFillColor(TEAL);c.drawString(xx+3,6,'referência de 5 s')

class Pipeline(Flowable):
    def __init__(self):Flowable.__init__(self);self.width=CW;self.height=144
    def draw(self):
        c=self.canv
        boxes=[(0,96,140,'Pergunta do usuário'),(172,96,140,'Embedding local'),(344,96,140,'Busca pgvector'),
               (344,33,140,'Seleção de locais'),(172,33,140,'LLM: rascunho'),(0,33,140,'Campos ou texto final')]
        for x,y,w,label in boxes:
            c.setFillColor(PALE);c.setStrokeColor(LINE);c.roundRect(x,y,w,34,4,fill=1,stroke=1)
            c.setFillColor(NAVY);c.setFont('Bold',8.5);c.drawCentredString(x+w/2,y+13,label)
        c.setStrokeColor(TEAL);c.setLineWidth(1)
        for x1,y1,x2,y2 in [(140,113,172,113),(312,113,344,113),(414,96,414,67),(344,50,312,50),(172,50,140,50)]:
            c.line(x1,y1,x2,y2)
            if x1!=x2:
                sg=1 if x2>x1 else -1;c.line(x2,y2,x2-sg*5,y2+3);c.line(x2,y2,x2-sg*5,y2-3)
            else:c.line(x2,y2,x2-3,y2+5);c.line(x2,y2,x2+3,y2+5)
        c.setFillColor(MUTED);c.setFont('Body',8);c.drawString(0,9,'O fluxo registrado preserva o rascunho e os documentos da própria execução.')

# Capa: o banner institucional é extraído, sem alteração, do modelo fornecido.
BANNER=DELIVERY/'fontes/capa_institucional.jpeg'
if not BANNER.exists():
    import pymupdf as fitz
    reference=Path.home()/'Downloads/BsBora_Semana_2.pdf'
    with fitz.open(reference) as src:
        BANNER.write_bytes(src.extract_image(src[0].get_images(full=True)[0][0])['image'])

STORY.extend([Spacer(1,0),Image(str(BANNER),width=CW-14,height=(CW-14)*421/834),Spacer(1,29)])
STORY.append(Paragraph('E N T R E G A  S E M A N A  3',ParagraphStyle('coverLabel',parent=ST['cover'],
                      fontSize=12,leading=16,textColor=TEAL)))
STORY.append(Spacer(1,8))
para('Comparação LLM × RAG','cover',False)
STORY.append(Paragraph('Metodologia, experimentos e decisão para o MVP',ParagraphStyle('coverSub',
                      parent=ST['body'],alignment=TA_CENTER,textColor=MUTED,fontSize=10.5)))
STORY.append(Spacer(1,10))
t=Table([['']],colWidths=[CW]);t.setStyle(TableStyle([('LINEABOVE',(0,0),(-1,-1),1.2,TEAL)]));STORY.append(t)
STORY.append(Spacer(1,13))
STORY.append(Paragraph('BsBora',ParagraphStyle('brand',parent=ST['cover'],fontSize=43,leading=50)))
STORY.append(Spacer(1,15))
for i,txt in enumerate(['<b>Grupo 4</b>','Brasília - DF','13 de novembro de 2026']):
    p=Paragraph(txt,ParagraphStyle('center'+str(i),parent=ST['body'],alignment=TA_CENTER,
                textColor=NAVY if i==0 else MUTED,fontSize=14 if i==0 else 11,leading=17));STORY.append(p)
MD.extend(['# Entrega Semana 3 - Comparação LLM × RAG','', 'BsBora | Grupo 4 | Brasília - DF | 13/11/2026',''])

# Espaço reservado para sumário, preenchido após a montagem das seções.
STORY.append(PageBreak());TOC_INDEX=len(STORY)
STORY.append(Spacer(1,1))

REPO='https://github.com/aleesousa/BsBora'
def gh(path,kind='blob',branch='main'):
    return REPO+'/'+kind+'/'+branch+'/'+path

def link(label,url):
    return f'<link href="{url}" color="#008899">{esc(label)}</link>'

def run_link(eid):
    p=RUNS['exp_'+eid][0]
    return link(eid,gh(str(p.relative_to(ROOT)).replace('\\','/')))

page(1,'Objetivo, metodologia e testes realizados')
para('O BsBora recomenda lazer no Distrito Federal. A Semana 3 comparou <b>LLM sem RAG e com RAG</b>, variou a busca e os geradores e testou validação factual para escolher a configuração do MVP. Foram feitas <b>12 execuções distintas: 10 reais e 2 simuladas</b>, organizadas em seis baterias completas e quatro rodadas auxiliares.')
heading('Método e amostra')
para('Cada bateria contém <b>30 perguntas pareadas</b>: 10 de ajuste e 20 identificadas como finais; por tipo, 10 de fatos locais, 8 de restrições combinadas, 6 de informação ausente e 6 de local fora do catálogo. O modo A recebe instruções e pergunta, sem catálogo; o modo B recebe documentos recuperados. O gabarito é usado apenas na avaliação.')
para('Os registros somam <b>191 pares reais (382 saídas)</b> e 20 pares simulados (40 saídas). As seis baterias respondem por 180 pares reais. Quatro cópias em referencia_anterior e o ZIP de E2 não contam como novas execuções. Os IDs abaixo são links para os JSONs completos.','small')
rows=[]
for c in IDS:
    ids='<br/>'.join(run_link(eid) for eid in IDS[c])
    policy='validated' if c in ['E5','E6'] else 'anterior à validação'
    config=('K=5 / 0,5' if c=='E2' else 'K=3 / 0,3')+'; '+policy
    rows.append([c+' - '+MODELS[c],config,ids])
rows.extend([
 ['Piloto real - Qwen 8B','10 pares; RAG: 27,22 s de mediana',run_link('1794317319_c85dd8')],
 ['Teste isolado - Qwen 3B','1 par; RAG: 6,52 s',run_link('1794484834_a3556d')],
 ['Simulação 1','10 pares; mock=true; tempo artificial',run_link('1794315318_a63179')],
 ['Simulação 2','10 pares; mock=true; tempo artificial',run_link('1794315630_f1e172')],
])
table(['Teste / modelo','Configuração ou escopo','Execuções de origem'],rows,[1.7,2.2,2.3])
para('<b>Controles:</b> histórico limpo por pergunta/modo e alternância A/B e B/A. E6 registra temperatura 0, contexto de 16.384 tokens e limite de 1.024 tokens gerados. Todas as baterias usam embeddinggemma:300m, Ollama local e catálogo passeios no Supabase/pgvector.','small')
para('<b>Limites:</b> as perguntas finais já foram reutilizadas; máquina, carga, rede, aquecimento e versões não foram uniformizados entre todas as rodadas. A comparação é exploratória. Esta revisão lê os arquivos locais, sem novas inferências nem verificação atual das páginas externas.','small')
source('JSONs vinculados acima; comparativo, protocolo e guia [R01-R03], na página 7.')

page(2,'Comparação quantitativa dos seis experimentos')
para('<b>A = sem RAG; B = resposta final com RAG.</b> As métricas foram recalculadas com o mesmo gabarito congelado. ROUGE-1 e ROUGE-L medem sobreposição de palavras/sequências. O cosseno textual usa contagens de palavras e trigramas, sem IDF ou embeddings semânticos. Esses indicadores não comprovam veracidade.','small')
heading('Qualidade textual e recuperação: A → B')
table(['Teste','ROUGE-1','ROUGE-L','Cosseno textual','Hit@K B'],[
 [c,fnum(METRICS[c]['A']['r1'],4)+' → '+fnum(METRICS[c]['B']['r1'],4),
  fnum(METRICS[c]['A']['rl'],4)+' → '+fnum(METRICS[c]['B']['rl'],4),
  fnum(METRICS[c]['A']['cos'],4)+' → '+fnum(METRICS[c]['B']['cos'],4),
  f"{METRICS[c]['B']['hit']}/24"] for c in IDS],[.55,1.55,1.55,1.55,.8])
para('O RAG melhora os três indicadores nas seis baterias. E3 tem o maior ROUGE-1/ROUGE-L agregado; E1, o maior cosseno. Hit@K exige ao menos um código esperado: só 24/30 perguntas entram no denominador. E2 também tem 20/24 no corte comum Hit@3; o resultado não garante todos os documentos ou fatos necessários.','small')
heading('Tempo total, prazo e sucesso técnico')
table(['Teste','Mediana A','Mediana B','Média B','P95 B','B ≤ 5 s','Sucesso B'],[
 [c,fnum(METRICS[c]['A']['median']),fnum(METRICS[c]['B']['median']),fnum(METRICS[c]['B']['mean']),
  fnum(METRICS[c]['B']['p95']),f"{METRICS[c]['B']['le5']}/30",f"{METRICS[c]['B']['ok']}/30"] for c in IDS],
 [.6,1,1,.95,.95,.9,1])
para('Tempos em segundos. A latência usa somente status ok: 30 por modo, exceto B de E5, com 29. O P95 usa interpolação linear na posição (n-1) × 0,95 dos tempos ordenados. “Até 5 s” usa todas as 30 tentativas. Todos os modos A têm 30/30 sucessos. Erros/saídas vazias recebem zero nas métricas textuais.','small')
callout('<b>E6 é a mais rápida:</b> mediana de 3,66 s e média de 4,36 s; 22/30 respostas (73,3%) em até 5 s. Ainda há P95 de 8,80 s e máximo de 12,01 s. Em E5, FIN-09 termina com resposta incompleta e saída final vazia após 80,31 s; esse erro não entra na latência dos sucessos.')
para('<b>Recorte das 20 finais:</b> E1 lidera ROUGE-1 (0,3841); E6 tem cosseno 0,5215, praticamente igual ao 0,5214 de E1, e mediana de 3,95 s. O maior ROUGE-1 muda em relação ao agregado, reforçando que não há um vencedor factual demonstrado só por essas métricas.','small')
source('seis baterias da página 3; gabarito [R04] e calculador [R05]. Agregados e 180 pares nos arquivos de evidências desta entrega.')

page(3,'O que mudou nos testes e por que mudou')
table(['Experimento','Resultado e interpretação','Implicação para o produto'],[
 ['E1 - Qwen 8B<br/>K=3 / 0,3','RAG eleva ROUGE-1 de 0,1872 a 0,3764 e recupera 24/24. Fornecer fichas reduz a dependência do conhecimento interno.','Referência textual útil, mas 30,14 s de mediana inviabilizam o prazo do chat.'],
 ['E2 - Qwen 8B<br/>K=5 / 0,5','Hit cai a 20/24; faltam códigos esperados em AJU-05, AJU-06, FIN-08 e FIN-12. Um corte mais exigente pode excluir fichas pertinentes a perguntas amplas.','K e limiar mudam juntos: não se isola a causa. K=3 / 0,3 é a combinação mais favorável entre as duas testadas, sem prova de ótimo universal.'],
 ['E3 - Qwen 3B<br/>anterior','Menor gerador mantém alto resultado textual e chega a 4,47 s de mediana. Mesmo com Hit 24/24, erra horários da Catedral, dias da Feira do Guará e duração do Museu Nacional.','Melhor base leve anterior à validação; recuperar a ficha correta não garante leitura fiel.'],
 ['E4 - Llama 3B<br/>anterior','Hit 24/24, mas ROUGE-1 0,3491 e mediana 5,53 s. Em FIN-12, reconhece “entrada franca”, mas não confirma gratuidade.','Não mostra vantagem sobre E3 no agregado. Os fatos ainda dependem da interpretação do gerador.'],
 ['E5 - Qwen 8B<br/>validated','Seleciona locais e monta 12/30 respostas por campos, mas mantém 24,88 s de mediana e falha em FIN-09.','Validação não elimina o custo nem a possibilidade de falha da chamada ao modelo maior.'],
 ['E6 - Qwen 3B<br/>validated','Monta 12/30 saídas por campos, completa 30/30 e reduz a mediana para 3,66 s. ROUGE-1 cai de 0,3819 (E3) a 0,3743; cosseno vai de 0,5184 a 0,5193.','Melhor equilíbrio observado para continuar o MVP; o resultado é do sistema completo, com recuperação, seleção e backend.']], [1.2,2.65,2.15])
heading('Exemplos que explicam o efeito da validação')
para('<b>AJU-01, entrada no MAB:</b> em E6, o rascunho diz que o preço não consta, embora a ficha registre R$ 0 e entrada gratuita. A resposta final por campos informa gratuidade: há correção observável na mesma execução. <b>FIN-05, Feira do Guará:</b> E3 dizia segunda a domingo; em E6, rascunho e final já dizem quarta a domingo. Essa melhora não pode ser atribuída só à montagem final.','small')
para('<b>FIN-13, duração do Museu Nacional:</b> E3 inventa uma hora; em E6, rascunho e final reconhecem o campo desconhecido. Reformular uma resposta já correta também pode reduzir ROUGE, sem piorar a factualidade.','small')
callout('<b>Com e sem LLM:</b> as doze saídas montadas por campos ainda passam pela chamada à LLM antes da substituição. Não houve bateria completa de recuperação + campos sem geração. A política selected existe no código, mas não tem bateria isolada preservada. São possibilidades para a próxima rodada, não resultados já medidos.')
source('JSONs de todas as baterias; análise qualitativa E6 [R06]; executor e regras factuais [R05/R07].')

page(4,'Escolha para o MVP e limites de qualidade')
callout('<b>Escolha: E6 como base para continuar o MVP.</b><br/>qwen2.5:3b + embeddinggemma:300m (768 dimensões) + K=3 / limiar 0,3 + política validated (local-campos-v2). Motivos: menor mediana/média, 30/30 sucessos, Hit@3 de 24/24 e tratamento por campos nas consultas cobertas.')
heading('O agregado esconde o gargalo das recomendações')
table(['Tipo em E6','N','Mediana B','P95 B','Até 5 s'],[
 [TYPE_NAMES[t],str(m['B']['n']),fnum(m['B']['median'])+' s',fnum(m['B']['p95'])+' s',
  f"{m['B']['le5']}/{m['B']['n']}"] for t,m in BY_TYPE.items()], [2.5,.45,1,1,.85])
para('Sete das oito recomendações com restrições passam de 5 s; a outra violação é AJU-10, com 5,03 s. Em E6, as medianas de recuperação e chamada ao modelo são 0,59 s e 3,11 s; nas restrições, 0,61 s e 5,48 s. As medianas dos componentes não precisam somar a do total. A mediana global abaixo de 5 s não aprova integralmente o RNF07.','small')
heading('Erros ainda presentes nas respostas finais de E6')
table(['Caso','Problema observado e evidência'],[
 ['AJU-06','Afirma adequação infantil do Museu Nacional; PSS-011 tem esse campo desconhecido.'],
 ['AJU-09 / 10','Expande MASP incorretamente e não corrige bem a premissa; sugere aplicativo de viagens para metrô Brasília-Paris.'],
 ['FIN-08','Confunde o orçamento de R$ 15 com a entrada do Parque Olhos d’Água, gratuita no cadastro.'],
 ['FIN-11 / 12','Omite Pedra Fundamental já recuperada; altera os horários do Espaço Lucio Costa em recomendação livre.']], [1.1,4.9])
para('<b>Avaliação humana:</b> os rótulos históricos de E1 registram 16/51 afirmações corretas sem RAG e 67/67 com RAG; 19/30 e 0/30 perguntas com afirmações sem suporte. Isso não valida as novas rodadas. E2/E6 têm notas humanas pendentes; a conferência acima é exploratória. A planilha mestra mistura 60 linhas com 22 campos e 182 com 20; IDs cegos não comprovam cegamento, pois os CSVs expõem o modo.','small')
heading('Condições para homologar o produto')
para('Corrigir fatos sem suporte nas recomendações e revisar fontes; concluir avaliação humana comum entre candidatos; medir perguntas inéditas e rodadas repetidas com máquina, carga e versões identificadas. Testar a resposta por campos antes da geração e variar K/limiar separadamente. Acompanhar precisão por afirmação, atendimento de todas as restrições, abstenção, P95 e proporção até 5 s.','small')
source('pacote E6, análise qualitativa [R06], configuração [R08] e planilhas históricas. Os preços/horários citados são os registros preservados, sem nova verificação externa.')

page(5,'Conclusão, reprodução e links do projeto')
para('O mínimo de quatro testes foi superado: <b>seis baterias completas</b>, mais piloto, teste isolado e duas simulações identificadas. O RAG melhora a aderência textual nas seis baterias; E6 oferece o melhor equilíbrio observado para o MVP. A escolha é acompanhada de pendências de qualidade e desempenho, sem afirmar “zero alucinações” ou homologação plena.')
heading('Rastreabilidade e reprodução')
para('E6 registra commit <b>f2a8779 / PR #20</b>, macOS 26.6 arm64, Python 3.14.6 e Ollama 0.32.5. O catálogo manteve 138 registros publicados e indexados, com hash igual antes/depois. O gabarito usa SHA-256 normalizado em LF; o resumo recalculado inclui também o hash binário da cópia CRLF do Windows.','small')
para('Para uma nova execução: ativar a .venv, iniciar Ollama, configurar qwen2.5:3b e o catálogo passeios conforme o guia, e usar uma pasta de saída inédita. O exemplo abaixo não foi executado para esta revisão.','small')
callout('<font size="8.1">python -m backend.experiments.run_comparison<br/>  --all --k 3 --threshold 0.3 --rag-policy validated<br/>  --questions-file documentos/semana-3/experimento2-3b/perguntas_experimento.json<br/>  --output-dir documentos/semana-3/nova-rodada<br/>  --csv-file documentos/semana-3/nova-rodada/avaliacao.csv</font>')
heading('Referências clicáveis')
REFS=[
 ('R00','Repositório oficial',REPO),
 ('R01','Comparativo geral de experimentos',gh('documentos/semana-3/comparativo_geral_experimentos_metricas.md')),
 ('R02','Protocolo e critérios de avaliação',gh('documentos/semana-3/protocolo_avaliacao_e_gabarito.md')),
 ('R03','Guia de execução dos experimentos',gh('documentos/semana-3/guia_execucao_experimentos.md')),
 ('R04','Perguntas e gabarito congelados',gh('documentos/semana-3/experimento2-3b/perguntas_experimento.json')),
 ('R05','Executor e código das métricas',gh('backend/experiments','tree')),
 ('R06','Conferência qualitativa de E6',gh('documentos/semana-3/experimento2-3b/analise_qualitativa.md')),
 ('R07','Regras de seleção e montagem factual',gh('backend/grounding.py')),
 ('R08','Configuração, versões e hashes de E6',gh('documentos/semana-3/experimento2-3b/configuracao_execucao.json')),
 ('R09','Código histórico avaliado em E6',REPO+'/tree/f2a877933bd1c6b1b894cb35d4ee21aef82d6b81'),
 ('R10','Entrega e demonstrações da Semana 2',gh('documentos/semana-2/Entrega','tree')),
]
table(['Ref.','Documento / conjunto','Localização'],[
 [rid,link(label,url),'github.com/aleesousa/BsBora' if rid=='R00' else
  ('backend/' if rid in ['R05','R07'] else ('commit f2a8779' if rid=='R09' else 'documentos/'))]
 for rid,label,url in REFS],[.55,3.65,1.8])
para('<b>Evidências complementares:</b> evidencias/metricas_por_pergunta.csv contém os 180 pares das seis baterias; metricas_consolidadas.csv, resumo_recalculado.json e inventario_execucoes.csv preservam agregados, recortes, denominadores e hashes. Os doze JSONs originais estão vinculados na página 3.','small')
para('O gerador fontes/gerar_relatorio_semana3.py republica o PDF e a versão textual sem chamar modelos ou banco. Os links foram montados a partir do remoto origin e dos caminhos locais; sua disponibilidade externa não foi revalidada. A apresentação mantém a capa institucional e a estrutura da Semana 2.','tiny')


# Sumário com navegação interna; as páginas são atualizadas após a primeira composição.
def toc_flowables(page_numbers=None):
    items=[Paragraph('Sumário',ST['h1']),Paragraph('Relatório consolidado da Semana 3',ST['body']),Spacer(1,5)]
    data=[]
    for num,title,anchor in SECTIONS:
        pn=(page_numbers or {}).get(num,num+2)
        data.append([Paragraph(f'<link href="#{anchor}" color="#1B1942">{num}. {esc(title)}</link>',ST['small']),
                     Paragraph(str(pn),ST['small'])])
    t=Table(data,colWidths=[CW-30,30]);t.setStyle(TableStyle([('VALIGN',(0,0),(-1,-1),'TOP'),
       ('LINEBELOW',(0,0),(-1,-1),.3,LINE),('TOPPADDING',(0,0),(-1,-1),4),('BOTTOMPADDING',(0,0),(-1,-1),4)]))
    items.extend([t,Spacer(1,15),Paragraph('<b>Critério de leitura:</b> resultados medidos, notas históricas e próximos experimentos são identificados separadamente. O PDF consolida todos os testes registrados; os arquivos originais permanecem preservados.',ST['small'])])
    return items

class ReportDoc(SimpleDocTemplate):
    def __init__(self,*a,**kw):super().__init__(*a,**kw);self.section_pages={}
    def afterFlowable(self,flow):
        if isinstance(flow,Paragraph) and flow.style.name=='h1' and '<a name="sec' in flow.text:
            import re
            num=int(re.search(r'name="sec(\d+)"',flow.text).group(1))
            self.section_pages[num]=self.page
            self.canv.bookmarkPage('sec'+str(num))
            self.canv.addOutlineEntry(f'{num}. '+SECTIONS[num-1][1],'sec'+str(num),0,False)

def decorate(canvas,doc):
    canvas.setTitle('BsBora - Entrega Semana 3: Comparação LLM x RAG')
    canvas.setAuthor('Grupo 4 - BsBora')
    canvas.setSubject('Metodologia, seis baterias completas, doze execuções e escolha para o MVP')
    if doc.page==1:return
    canvas.saveState();canvas.setStrokeColor(LINE);canvas.setLineWidth(.4)
    canvas.line(M,H-41,W-M,H-41);canvas.setFillColor(NAVY);canvas.setFont('Bold',7.6)
    canvas.drawRightString(W-M,H-35,'BsBora  |  Entrega Semana 3')
    canvas.setFillColor(MUTED);canvas.setFont('Body',7.4)
    canvas.drawCentredString(W/2,31,f'Página {doc.page}')
    canvas.restoreState()

def build(path,pages=None):
    import copy
    story=copy.deepcopy(STORY[:TOC_INDEX]+toc_flowables(pages)+STORY[TOC_INDEX+1:])
    doc=ReportDoc(str(path),pagesize=A4,leftMargin=M,rightMargin=M,topMargin=61,bottomMargin=53)
    doc.build(story,onFirstPage=decorate,onLaterPages=decorate)
    return doc.section_pages

first_pages=build(TMP/'composicao_inicial.pdf')
final_pages=build(OUTPUT,first_pages)
assert final_pages==first_pages, 'Paginação alterada após atualização do sumário'
shutil.copy2(OUTPUT,DELIVERY/'BsBora_Semana_3.pdf')

# Versão textual revisável, com referências completas.
import re
md='\n'.join(MD)
md=re.sub(r'<link href="([^"]+)"[^>]*>(.*?)</link>',lambda m:f'[{m[2]}]({m[1]})',md)
md=re.sub(r'<[^>]+>','',md)
md=md.replace('−','-').replace('–','-').replace('—','-')
md+='\n\n## Endereços completos das referências\n\n'
md+='\n'.join(f'- [{rid} - {label}]({url})' for rid,label,url in REFS)+'\n'
(DELIVERY/'entregavel-semana-3.md').write_text(md,encoding='utf-8')

readme='''# Entrega - Semana 3: comparação LLM × RAG

Relatório de 7 páginas, consolidado em 13/11/2026, seguindo a apresentação da Semana 2.
A primeira página é a capa e a segunda é o sumário; as cinco restantes reúnem o conteúdo.
Inclui seis baterias completas, doze execuções únicas e a escolha de E6 como base
para continuar o MVP, com limites de qualidade e desempenho explícitos.

| Arquivo | Conteúdo |
| --- | --- |
| [Relatório em PDF](BsBora_Semana_3.pdf) | Documento final com sumário navegável, comparações, metodologia, exemplos, arquitetura e referências. |
| [Versão textual](entregavel-semana-3.md) | Conteúdo do relatório para revisão e manutenção. |
| [Métricas consolidadas](evidencias/metricas_consolidadas.csv) | Agregados por bateria e modo, incluindo P95 e proporção até 5 s. |
| [Métricas por pergunta](evidencias/metricas_por_pergunta.csv) | Os 180 pares reais das seis baterias: respostas, gabarito, métricas, tempo e status. |
| [Resumo recalculado](evidencias/resumo_recalculado.json) | Método, denominadores, recortes e configuração das execuções. |
| [Inventário das execuções](evidencias/inventario_execucoes.csv) | Doze IDs únicos, caminhos e hashes dos JSONs originais. |
| [Gerador do relatório](fontes/gerar_relatorio_semana3.py) | Recalcula e publica sem novas chamadas ao modelo ou ao banco. |

As evidências e os relatórios históricos da pasta superior foram preservados.
O PDF da pasta de entrega e a cópia em `output/pdf/` têm conteúdo idêntico.

Para reproduzir, na raiz do projeto, com `reportlab` e `pymupdf` instalados:

```powershell
.\\.venv\\Scripts\\python.exe documentos/semana-3/Entrega/fontes/gerar_relatorio_semana3.py
```

O gerador utiliza o banner institucional extraído do PDF modelo e preservado em
`fontes/capa_institucional.jpeg`. Usa Arial quando disponível e fontes padrão
como alternativa. Requer os JSONs originais e o gabarito congelado da Semana 3.
'''
(DELIVERY/'README.md').write_text(readme,encoding='utf-8')

# Renderização e verificações estruturais. A inspeção visual ocorre após a geração.
import pymupdf as fitz
with fitz.open(OUTPUT) as pdf:
    texts=[p.get_text() for p in pdf]
    pages_info=[]
    for idx,p in enumerate(pdf):
        p.get_pixmap(matrix=fitz.Matrix(1.25,1.25)).save(str(TMP/f'pagina-{idx+1:02d}.png'))
        pages_info.append({'page':idx+1,'chars':len(texts[idx]),'links':len(p.get_links())})
    assert len(pdf)==7 and len(SECTIONS)==5, f'Quebra inesperada: {len(pdf)} páginas; o limite é 7'
    assert final_pages=={1:3,2:4,3:5,4:6,5:7}, 'Capa, sumário ou seções fora das páginas previstas'
    assert 'Sumário' in texts[1] and 'Comparação LLM' in texts[0]
    assert all(r['experiment_id'].replace('exp_','') in '\n'.join(texts) for r in INVENTORY), 'Execução ausente do relatório'
    assert all(len(t)>250 for t in texts[1:]), 'Página de conteúdo quase vazia'
    assert len(pdf.get_toc())==len(SECTIONS)
    assert '12 execuções' in ' '.join(' '.join(texts).split())
    assert '22/30' in '\n'.join(texts)
    assert all('\ufffd' not in t for t in texts), 'Caractere de substituição no PDF'
    (TMP/'texto_final.txt').write_text('\n\n'.join(texts),encoding='utf-8')
    (TMP/'verificacao_estrutural.json').write_text(json.dumps({'pages':len(pdf),'sections':final_pages,
       'page_info':pages_info,'pdf_sha256':hashlib.sha256(OUTPUT.read_bytes()).hexdigest()},ensure_ascii=False,indent=2),encoding='utf-8')
print(json.dumps({'pdf':str(OUTPUT),'delivery':str(DELIVERY),'section_pages':final_pages,
    'total_pages':len(SECTIONS)+2,'real_runs':10,'simulated_runs':2,'real_pairs':191},ensure_ascii=False,indent=2))
