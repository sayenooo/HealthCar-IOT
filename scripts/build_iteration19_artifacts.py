"""Build a printable, portable, explicitly research-only BDAPP release review."""
from __future__ import annotations

import json
from pathlib import Path
import sys

import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/'src'))
from healthcar.research_release import save_audit

OUT=ROOT/'results/iteration19/FINAL_RESEARCH_AUDIT'
REPORTS=ROOT/'reports'


def generate_charts(r):
    bdir=ROOT/'results/iteration13/REAL_BMW_I3_EIGHT_TRIPS'
    bm=pd.read_csv(bdir/'leave_one_trip_out_metrics.csv').sort_values('test_trip')
    x=np.arange(len(bm));fig,ax=plt.subplots(figsize=(10.8,4.8))
    ax.bar(x-.19,bm.test_mae_kw,width=.38,label='Selected ML model')
    ax.bar(x+.19,bm.median_baseline_mae_kw,width=.38,label='Train-median baseline',alpha=.73)
    ax.set_xticks(x,bm.test_trip,rotation=0)
    ax.set_ylabel('Held-out absolute error (kW)')
    ax.set_title('Field EV research | unseen BMW i3 trips')
    ax.grid(axis='y',alpha=.2)
    ax.legend(frameon=False)
    fig.tight_layout();fig.savefig(OUT/'bmw_holdout_model_comparison.png',dpi=180);plt.close(fig)

    ext=pd.DataFrame(r['data_evidence']['calce']).sort_values('horizon_cycles')
    fig,ax=plt.subplots(figsize=(9.6,4.4))
    x=np.arange(len(ext))
    ax.bar(x-.19,ext.nasa_fixed_width_pp,width=.38,label='NASA fixed')
    ax.bar(x+.19,ext.online_width_pp,width=.38,label='Online adaptive',alpha=.72)
    for i,rr in enumerate(ext.itertuples()):
        ax.annotate(f'{rr.nasa_fixed_coverage:.1%}',(i-.19,rr.nasa_fixed_width_pp),textcoords='offset points',xytext=(0,5),ha='center',fontsize=8)
        ax.annotate(f'{rr.online_coverage:.1%}',(i+.19,rr.online_width_pp),textcoords='offset points',xytext=(0,5),ha='center',fontsize=8)
    ax.set_xticks(x,[f'{int(h)} cycles' for h in ext.horizon_cycles])
    ax.set_ylabel('Mean 90% interval width (SOH percentage points)')
    ax.set_title('External laboratory evaluation | coverage annotated above bars')
    ax.grid(axis='y',alpha=.2)
    ax.set_ylim(0,max(ext.online_width_pp)*1.25);ax.legend(frameon=False)
    fig.tight_layout();fig.savefig(OUT/'external_interval_cost.png',dpi=180);plt.close(fig)


def create_notebook():
    import nbformat as nbf
    from nbclient import NotebookClient
    cells=[
        nbf.v4.new_markdown_cell('# HealthCar | Iteration 19 — Evidence-Locked Research Audit\n\n'
              'BDAPP final architecture review. **These are independent experiments, not one calibrated vehicle fault prediction system.**'),
        nbf.v4.new_code_cell('''from pathlib import Path
import sys, json
import pandas as pd
from IPython.display import display, Image
ROOT=Path.cwd()
sys.path.insert(0,str(ROOT/'src'))
from healthcar.research_release import audit_research_results, authorize_research_claim, UnsupportedResearchClaim
report=audit_research_results(ROOT)
print('Frozen evidence files checked:', len(report['file_sha256']))
print('Research assets:',len(report['asset_registry']))
print('Release:',report['scope'])'''),
        nbf.v4.new_markdown_cell('## Study A: Field-EV operating-power expectation\n\n'
              'One BMW i3 model, eight trips; no fault labels. Power is derived from voltage/current means and is NOT battery SOH.'),
        nbf.v4.new_code_cell('''print(json.dumps(report['data_evidence']['bmw'],indent=2))
display(pd.read_csv(ROOT/'results/iteration13/REAL_BMW_I3_EIGHT_TRIPS/leave_one_trip_out_metrics.csv')[['test_trip','n_test','selected_model','test_mae_kw','median_baseline_mae_kw','regime_flags','notifications']])
display(Image(filename=str(ROOT/'results/iteration19/FINAL_RESEARCH_AUDIT/bmw_holdout_model_comparison.png')))'''),
        nbf.v4.new_markdown_cell('## Study B: Cross-cell laboratory SOH forecasts\n\n'
              'NASA is evaluated with whole-cell holdouts; CALCE provides secondary-source external aggregated metrics. No matched onboard vehicle degradation labels.'),
        nbf.v4.new_code_cell('''display(pd.DataFrame(report['data_evidence']['nasa']))
display(pd.DataFrame(report['data_evidence']['calce']))
display(Image(filename=str(ROOT/'results/iteration19/FINAL_RESEARCH_AUDIT/external_interval_cost.png')))'''),
        nbf.v4.new_markdown_cell('## Study C: Laboratory SOH threshold research\n\n'
              'Overlapping windows cannot be treated as independent failure events, and 80% is an illustrative threshold.'),
        nbf.v4.new_code_cell('''print('80% SOH, 10-cycle window; four laboratory events')
print(json.dumps(report['data_evidence']['nasa_lab_threshold_80pct_h10'],indent=2))'''),
        nbf.v4.new_markdown_cell('## Product claim gate and provenance\n\n'
              'A lab battery forecast must not be attached to a road EV. Model output is research-only.'),
        nbf.v4.new_code_cell('''print(pd.DataFrame([{'capability':k,'status':v} for k,v in report['release_gates'].items()]).to_string(index=False))
print('\\nPermitted lab forecast:',authorize_research_claim('NASA_CAPACITY_AGING','capacity_forecast'))
try:
    authorize_research_claim('NASA_CAPACITY_AGING','capacity_forecast',target_asset_id='BMW_I3_EIGHT_DRIVING_TRIPS')
except UnsupportedResearchClaim as exc:
    print('Correctly rejected:', exc)
print('\\nLimitations:')
for problem in report['warnings']:
    print(' -', problem)'''),
    ]
    nb=nbf.v4.new_notebook(cells=cells,metadata={'kernelspec':{'display_name':'Python 3','language':'python','name':'python3'}})
    p=ROOT/'notebooks/19_final_research_release_audit.ipynb'
    client=NotebookClient(nb,timeout=150,kernel_name='python3',resources={'metadata':{'path':str(ROOT)}})
    client.execute()
    nbf.write(nb,p)
    numoutputs=sum(len(c.get('outputs',[])) for c in nb.cells)
    return p,numoutputs


def make_pdf(report):
    from reportlab.pdfgen.canvas import Canvas
    from reportlab.lib.colors import HexColor
    from reportlab.pdfbase import pdfmetrics
    from reportlab.pdfbase.ttfonts import TTFont
    from reportlab.lib.utils import ImageReader

    fpath=Path(matplotlib.get_data_path())/'fonts'/'ttf'/'DejaVuSans.ttf'
    pdfmetrics.registerFont(TTFont('HCDejaVu',str(fpath)))
    font='HCDejaVu'
    dest=REPORTS/'HealthCar_Iteration19_Final_ML_Architecture_EN.pdf'
    W,H=595.28,841.89
    c=Canvas(str(dest),pagesize=(W,H))
    ink=HexColor('#182633');mute=HexColor('#647581');accent=HexColor('#316D85');light=HexColor('#EEF4F7')
    gray=HexColor('#D5DFE3')
    def t(x,y,v,size=9,color=ink):
        c.setFont(font,size);c.setFillColor(color);c.drawString(x,y,v)
    def footer(page):
        c.setStrokeColor(gray);c.line(46,45,W-46,45)
        t(46,31,'HEALTHCAR  /  BDAPP RESEARCH RELEASE  /  2026',7,mute)
        t(W-91,31,f'PAGE {page} / 3',7,mute)
    def start(page,title,tag):
        c.setFillColor(light);c.rect(0,H-95,W,95,stroke=0,fill=1)
        t(46,H-36,'HEALTHCAR  /  ITERATION 19',9,accent)
        t(46,H-64,title,16)
        t(46,H-82,tag,8,mute)
        footer(page)
    def lines(y,texts,sz=9,leading=17):
        for s in texts:
            t(50,y,s,sz);y-=leading
        return y
    def section(y,heading):
        t(46,y,heading,11,accent);return y-23
    def rule(y):
        c.setStrokeColor(gray);c.line(46,y,W-46,y)
    def pill(x,y,w,h,number,label):
        c.setFillColor(light);c.roundRect(x,y,w,h,9,stroke=0,fill=1)
        t(x+12,y+h-24,number,15,ink);t(x+12,y+h-43,label,8,mute)
    def figure(path,x,y,w,h):
        c.drawImage(ImageReader(str(path)),x,y,width=w,height=h,preserveAspectRatio=True,anchor='c',mask='auto')

    start(1,'Final ML Architecture & Evidence Audit','RESEARCH READY  /  NOT A VALIDATED VEHICLE FAILURE PREDICTOR')
    pill(46,647,157,65,'8 trips','BMW i3 · field driving')
    pill(215,647,157,65,'4 cells','NASA · lab capacity')
    pill(384,647,165,65,'6 cells','CALCE · external lab')
    y=section(619,'01   Architecture: preserve the physical asset')
    y=lines(y,['Source-aware ingestion  >  Quality gates  >  ML research inference',
               '          |                          |',
               '     Road EV domain        Laboratory capacity domain',
               '     power / novelty        SOH forecasts / threshold studies',
               '          /__________________  __________________/',
               '                             |',
               '          Evidence registry + scope-specific review reports',
               '          BLOCK: vehicle-fault probability and repair decisions'],8,16)
    y=section(452,'02   BMW i3: 563 held-out 10-second operating windows')
    b=report['data_evidence']['bmw']
    t(50,y,f'Pooled MAE {b["mae_kw"]:.3f} kW vs train-median baseline {b["baseline_mae_kw"]:.3f} kW.',8);y-=18
    t(50,y,f'{b["review_flags"]} unverified review flags; {b["notifications"]} notifications after policy.',8);y-=23
    figure(OUT/'bmw_holdout_model_comparison.png',48,94,502,260)
    t(50,77,'Not failure classification. Current power is computed from rounded pack voltage/current.',7,mute)
    c.showPage()

    start(2,'SOH Forecasting & External Validation','WHOLE-CELL HOLDOUTS  /  EXTERNAL SOURCE TRANSFER  /  NO EV FAILURE LABELS')
    y=section(715,'03   NASA: forecast accuracy on previously unseen lab cells')
    t(49,y,'Horizon',8,mute);t(154,y,'Selected MAE',8,mute);t(283,y,'Persistence MAE',8,mute);t(440,y,'Interval coverage',8,mute);y-=20
    for row in report['data_evidence']['nasa']:
        t(51,y,f'{row["horizon_cycles"]} cycle(s)',8)
        t(158,y,f'{row["selected_mae_pp"]:.3f} pp',8)
        t(290,y,f'{row["persistence_mae_pp"]:.3f} pp',8)
        t(440,y,f'{row["selected_coverage"]:.1%}',8)
        y-=22
    y-=18
    y=section(y,'04   CALCE external study: the interval-width tradeoff')
    t(49,y,'NASA-fixed bands already cover ~91–92% of CALCE recorded outcomes.',8);y-=18
    t(49,y,'Online calibration adds width for only modest coverage gains.',8);y-=18
    figure(OUT/'external_interval_cost.png',46,251,503,255)
    y=section(226,'05   Laboratory threshold event, NOT a vehicle fault')
    e=report['data_evidence']['nasa_lab_threshold_80pct_h10']
    t(49,y,f'80% SOH; ten recorded cycles: selected {e["validation_selected"]["window_true_positives"]}/40;'
           f' drift {e["mean_drift"]["window_true_positives"]}/40 timely-positive windows.',8)
    t(49,y-21,'Only four independent first-passage events; forecasts windows overlap.',8)
    t(49,84,'MAE = absolute SOH error in percentage points; interval coverage has no guarantee.',7,mute)
    c.showPage()

    start(3,'Release Gates, Limits & Reproduction','EVIDENCE-LOCKED POLICY  /  SAFE COMMUNICATION')
    y=section(711,'06   Capability release matrix')
    labels={
        'field_operational_screening':'Operational pattern review',
        'lab_capacity_forecast':'Laboratory SOH forecast',
        'lab_first_threshold_crossing':'Laboratory SOH threshold review',
        'road_ev_soh_inference':'SOH for monitored road vehicle',
        'vehicle_failure_probability':'Vehicle fault probability',
        'repair_replacement_decision':'Automatic repair / replacement advice',
    }
    for key,status in report['release_gates'].items():
        t(49,y,labels[key],8)
        t(336,y,'RESEARCH' if status=='RESEARCH_ONLY' else 'BLOCKED',8,accent if status=='RESEARCH_ONLY' else HexColor('#A04940'))
        rule(y-9);y-=32
    y-=5
    y=section(y,'07   Deployment decisions')
    y=lines(y,['RETAIN  ·  Source-aware quality audit and trip-level operating-power baseline.',
               'RETAIN  ·  Simple SOH drift and Persistence as required lab benchmarks.',
               'RETAIN  ·  Fixed externally tested intervals as a reporting reference.',
               'RESTRICT  ·  Contextual alerts to RESEARCH REVIEW, not car-fault diagnosis.',
               'REJECT  ·  One universal EV health score across NASA / CALCE / BMW / Bolt.',
               'REJECT  ·  Any asserted failure probability from unlabeled measurements.'],7.7,20)
    y-=7
    y=section(y,'08   Evidence needed before a true predictive-maintenance claim')
    y=lines(y,['1. Longitudinal fleet telemetry with vehicle identity and aligned BMS channels.',
               '2. Confirmed failure dates, workshop interventions and censoring labels.',
               '3. Prospective holdout by vehicle / time and actual fault-alarm workload.',
               '4. Calibration of risk, subgroup shift, clear escalation and human review.'],7.8,20)
    y-=9
    y=section(y,'09   Reproducible audit')
    y=lines(y,['python scripts/run_iteration19_release_audit.py',
               'python scripts/build_iteration19_artifacts.py',
               'python -m pytest -q',
               'The audit cross-checks saved result tables, not inaccessible raw CALCE XLSX.'],7.7,18)
    t(49,75,'Sources & per-file SHA256: results/iteration19/FINAL_RESEARCH_AUDIT/evidence_audit.json',7,mute)
    c.save()
    return dest


def write_markdown(report,notebook_outputs):
    b=report['data_evidence']['bmw']
    nasa=pd.DataFrame(report['data_evidence']['nasa'])
    ext=pd.DataFrame(report['data_evidence']['calce'])
    th=report['data_evidence']['nasa_lab_threshold_80pct_h10']
    p=REPORTS/'STEP_125_132_FINAL_ML_ARCHITECTURE_RU.md'
    lines=[
        '# HealthCar | Iteration 19 — Финальный ML-аудит для BDAPP',
        '',
        '> **Уровень готовности: проверенные исследовательские компоненты. НЕ сертифицированная система прогнозирования отказов автомобиля.**',
        '',
        '## Step 125. Инвентаризация исследовательских данных',
        '',
        'Аудит использовал сохранённые outputs из Iterations 13, 15, 17 и 18; 8 CSV-файлов проверены по согласованности',
        'с данными отдельных тестовых наблюдений, агрегированными метриками и проверками на source-mismatch.',
        'NASA и BMW проверены по записям сохранённых прогнозов; CALCE — только по *агрегатам*, поскольку оригинальный',
        'CSV или лабораторные XLSX не входят в локальный ZIP.',
        '',
        '## Step 126. Final ML architecture — две независимые ветки',
        '',
        '```text',
        '       EV telemetry (BMW i3 etc.)       LAB capacity cycles (NASA / CALCE)',
        '                  |                               |',
        '    quality checks + provenance         quality checks + provenance',
        '                  |                               |',
        '     operating-regime prediction      SOH baseline / drift forecast',
        '                  |                               |',
        '       residual + novelty review      forecast interval + first-passage review',
        '                  |                               |',
        '          [EVIDENCE / ASSET REGISTRY / RELEASE POLICY]',
        '                  |                               |',
        '    research notification ONLY       lab research forecast ONLY',
        '```',
        '',
        'Ветви нельзя соединить в оценку риска поломки одного автомобиля: нет физических связок между наблюдениями.',
        '',
        '## Step 127. Реальная поездка BMW i3 — проверка метрик',
        '',
        f'- {b["road_ev_trips"]} поездок одной модели, {b["derived_windows"]} квантованных 10-секундных окон.',
        f'- Leave-one-trip-out MAE **{b["mae_kw"]:.3f} кВт**; базовый прогноз медианой **{b["baseline_mae_kw"]:.3f} кВт**.',
        f'- {b["review_flags"]} research flags; {b["notifications"]} notification events (не подтверждённые неисправности).',
        '- Цель регрессии: текущая мощность, вычисленная из усреднённых тока и напряжения; это НЕ прогноз SOH.',
        '- В признаках regression нет текущего тока; Isolation Forest отдельно анализирует измеренный ток.',
        '- Валидация по поездкам, не по независимым автомобилям. Без labels нельзя оценить true-fault precision/FPR.',
        '',
        '## Step 128. NASA — прогноз на неизвестной лабораторной ячейке',
        '',
        '| Горизонт | Selected MAE, п.п. | Persistence MAE, п.п. | Покрытие selected интервала |',
        '|---|---:|---:|---:|',
    ]
    for v in nasa.itertuples(index=False):
        lines.append(f'| {v.horizon_cycles} | {v.selected_mae_pp:.3f} | {v.persistence_mae_pp:.3f} | {v.selected_coverage:.1%} |')
    lines += [
        '',
        'Модель на других батареях по валидации выбиралась без test labels. Простая drift-модель конкурентоспособна',
        'и часто превосходит сложные ML-модели на 5/10 циклах; нельзя объявлять Random Forest обязательным.',
        '',
        '## Step 129. CALCE — независимая лабораторная переносимость',
        '',
        '| Горизонт | N | NASA-fixed coverage | Online coverage | Fixed width (п.п.) | Online width (п.п.) |',
        '|---|---:|---:|---:|---:|---:|',
    ]
    for v in ext.itertuples(index=False):
        lines.append(f'| {v.horizon_cycles} | {v.forecast_origins} | {v.nasa_fixed_coverage:.1%} | {v.online_coverage:.1%} | {v.nasa_fixed_width_pp:.3f} | {v.online_width_pp:.3f} |')
    lines += [
        '',
        '**Рекомендация:** для исследовательской отчётности предпочесть объяснимый фиксированный baseline',
        'сложной online-адаптации, если дополнительная ширина интервала не оправдана целевым применением.',
        'Предыдущее исследование не является доказательством гарантированного покрытия в новом домене.',
        '',
        '## Step 130. NASA — early warning',
        '',
        f'- При 80% SOH и горизонте 10 циклов selected policy обнаружила {th["validation_selected"]["window_true_positives"]}/40 положительных окон.',
        f'- Простая drift policy обнаружила {th["mean_drift"]["window_true_positives"]}/40; persistence 0/40.',
        '- Это 40 перекрывающихся прогнозных окон **вокруг четырёх независимых событий**, не 40 поломок.',
        '- Порог 80% — иллюстрация лабораторного исследования, не инструкция по обслуживанию BMW.',
        '',
        '## Step 131. Программные safety/evidence gates',
        '',
        '| Capability | Policy |',
        '|---|---|',
    ]
    for k,v in report['release_gates'].items():lines.append(f'| `{k}` | `{v}` |')
    lines += [
        '',
        'Функция `authorize_research_claim` отвергает перенос прогнозов между asset IDs, несуществующие',
        'свидетельства fault labels и любое утверждение о вероятности отказа/необходимости ремонта.',
        'Тесты специально подменяют сохранённые predictions/metrics, чтобы убедиться, что аудит завершается ошибкой.',
        '',
        '## Step 132. Готовность к защите и открытые научные задачи',
        '',
        '**Можно докладывать:** построены реальный EV operational-signal baseline и независимый лабораторный SOH',
        'forecast pipeline, исследована переносимость между поездками/батареями, latency of alerts и интервал uncertainty.',
        '',
        '**Нельзя докладывать как доказанное:** общий health score автомобиля, точность классификации его отказов,',
        'проверенный remaining useful life автомобильного компонента, диагностическую достоверность любого алерта.',
        '',
        '**Следующие данные для Production:** long-term BMS + vehicle_id, реальные fault/maintenance event labels,',
        'censored negative events, unbiased multi-vehicle prospective time split, failure costs и эксплуатационные ограничения.',
        '',
        '## Запуск на Windows',
        '',
        '```powershell',
        'python scripts/run_iteration19_release_audit.py',
        'python scripts/build_iteration19_artifacts.py',
        'python -m pytest -q',
        '```',
        '',
        f'Notebook выполнен; число отображённых output-блоков: {notebook_outputs}.',
        'Шрифт PDF берётся из установленного Matplotlib (не Linux-specific path).',
        '',
        '## Доказательная база и ссылки',
        '',
        '- BMW i3: https://github.com/HardikJain98/Temperature-Prediction-in-EVs',
        '- NASA PCoE: https://www.nasa.gov/intelligent-systems-division/discovery-and-systems-health/pcoe/pcoe-data-set-repository/',
        '- CALCE published derived: https://github.com/RanitDas21/CALCE_CS2_Battery_SOH_ML',
        '- Bolt standalone pack: https://github.com/finepos/bolt-bicm-empirical-data',
        '- Tesla: https://github.com/SUNY-MEC-MEIC-Lab/EV-PINO',
        '- Локальные SHA256 сохранённых evidence-файлов: `results/iteration19/FINAL_RESEARCH_AUDIT/evidence_audit.json`.',
    ]
    p.write_text('\n'.join(lines)+'\n',encoding='utf-8')
    return p


def main():
    OUT.mkdir(parents=True,exist_ok=True);REPORTS.mkdir(parents=True,exist_ok=True)
    r=save_audit(ROOT,OUT)
    generate_charts(r)
    notebook,outputs=create_notebook()
    pdf=make_pdf(r)
    md=write_markdown(r,outputs)
    print(json.dumps({'audit_assets':len(r['asset_registry']),'checked_csv_sha256':len(r['file_sha256']),
                      'pdf':str(pdf),'notebook':str(notebook),'notebook_outputs':outputs,'report':str(md)},indent=2))

if __name__=='__main__':main()
