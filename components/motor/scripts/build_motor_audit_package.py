"""Freeze motor task cards and export the completed sample-audit milestone."""
from pathlib import Path
import json,hashlib,zipfile,sys,shutil
import numpy as np,pandas as pd
from scipy.io import loadmat
from scipy.stats import kurtosis
from scipy.signal import welch
from reportlab.platypus import SimpleDocTemplate,Paragraph,Table,TableStyle,PageBreak
from reportlab.lib.styles import getSampleStyleSheet,ParagraphStyle
from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
import fitz

ROOT=Path(__file__).resolve().parents[1];OUT=ROOT/'results';DOCS=ROOT/'docs';BASE=ROOT.parent
def dump(path,data):path.write_text(json.dumps(data,ensure_ascii=False,indent=2),encoding='utf8')

def features():
    rows=[]
    for path in sorted((ROOT/'data/samples').glob('*.mat')):
        data=loadmat(path,simplify_cells=True);data=next(v for k,v in data.items() if not k.startswith('_'))
        row=dict(file=path.name,bearing_id=path.stem.split('_')[-2],condition_id='_'.join(path.stem.split('_')[:3]))
        for y in data['Y']:
            if y['Name'] not in ['phase_current_1','phase_current_2','vibration_1']:continue
            raw=np.asarray(y['Data'],float)
            assert len(raw)>=256000 and np.isfinite(raw).all()
            a=raw[:256000]-raw[:256000].mean()
            rms=np.sqrt(np.mean(a*a));peak=np.max(np.abs(a))
            freq,power=welch(a,fs=64000,nperseg=4096)
            total=np.trapezoid(power,freq)
            prefix=y['Name']
            row[prefix+'_centered_rms']=float(rms)
            row[prefix+'_kurtosis']=float(kurtosis(a,fisher=False))
            row[prefix+'_crest_factor']=float(peak/rms)
            for lower,upper in [(0,1000),(1000,5000),(5000,20000)]:
                mask=(freq>=lower)&(freq<upper)
                row[prefix+f'_band_{lower}_{upper}_fraction']=float(np.trapezoid(power[mask],freq[mask])/total)
        rows.append(row)
    pd.DataFrame(rows).to_csv(OUT/'paderborn_sample_features.csv',index=False)
    return rows

def main():
    s=json.loads((OUT/'audit_summary.json').read_text());channels=pd.read_csv(OUT/'paderborn_channel_audit.csv');inventory=pd.read_csv(OUT/'pronostia_bearing_inventory.csv')
    feature_rows=features()
    healthy=['K001','K002','K003','K004','K005','K006'];damaged=['KA04','KA15','KA16','KI04','KI14','KI16']
    folds=[dict(test=['K001','K002','KA04','KA15'],tuning=['K003','KI04'],calibration=['K004','KI14'],fit=['K005','K006','KA16','KI16']),dict(test=['K003','K004','KA16','KI04'],tuning=['K005','KI14'],calibration=['K006','KI16'],fit=['K001','K002','KA04','KA15']),dict(test=['K005','K006','KI14','KI16'],tuning=['K001','KA04'],calibration=['K002','KA15'],fit=['K003','K004','KA16','KI04'])]
    checks=[]
    for i,f in enumerate(folds):
        groups=list(f.values());all_ids=[x for group in groups for x in group]
        assert len(all_ids)==12 and len(set(all_ids))==12 and set(all_ids)==set(healthy+damaged)
        assert all(any(x.startswith('K00') for x in group) and any(not x.startswith('K00') for x in group) for group in groups)
        checks.append(dict(check='planned_A_group_roles_disjoint_and_class_covered',fold=i+1,passed=True))
    b_ids=sorted(inventory.bearing_id.tolist());bfolds=[]
    for test in b_ids:
        cond=int(test[7]);fit=[x for x in b_ids if int(x[7])==cond and x!=test];pool=[]
        for c in (1,2,3):
            if c==cond:continue
            group=sorted(x for x in b_ids if int(x[7])==c);fit.append(group[0]);pool.append(group[1])
        f=dict(test=[test],fit=fit,tuning=[pool[0]],calibration=[pool[1]])
        assert len(set(x for g in f.values() for x in g))==6 and {int(x[7]) for x in fit}=={1,2,3}
        bfolds.append(f);checks.append(dict(check='planned_B_roles_disjoint_all_regimes_in_fit',test=test,passed=True))
    cards=[dict(id='MOTOR-A',status='PROTOCOL_FIXED_NOT_TRAINED',research_question='Can motor phase-current and vibration features distinguish healthy and physically damaged drive-system bearings under changed operating conditions?',
        physical_scope='Paderborn external bearing test module in a PMSM-driven electromechanical drivetrain; not an EV traction-motor deployment',
        target='binary current state: healthy vs documented natural damage',secondary_target='outer/inner ring state only after sufficient group coverage',
        planned_bearings=healthy+damaged,excluded_primary_cohort='12 artificially seeded bearing states; reserved as a separate sensitivity study',
        observation='one original four-second recording; optional subwindows stay in the same recording and bearing partition',
        input_branches=['phase_current_1 + phase_current_2','vibration_1','currents + vibration ablation'],context='nominal rpm/load/force from filename; raw torque scaling unresolved',
        feature_convention='first 256000 finite points at nominal 64000 Hz per high-rate signal; center within completed record; RMS, kurtosis, crest factor, relative spectral band power; no cross-rate row joins',
        baselines=['majority class','RMS threshold chosen on tuning','standardized logistic regression'],models=['RBF SVM','Random Forest'],
        split=folds,threshold_selection='independent calibration bearing groups; persistence of 2 of 3 consecutive recordings is a proposed review policy, to be tested only where order is documented',
        metrics=['bearing-balanced macro F1','damaged-class recall','confusion matrix','per-regime errors','current-only vs vibration-only ablation','record-level and episode alert workload'],
        acceptance='before test: fix minimum useful macro-F1 difference (proposed +0.05 absolute) versus best tuning baseline; report baseline if ML fails; no deployment claim from tiny test groups',
        current_data_gap='Only K001 and KA04 sample records are locally audited; remaining planned bearings/conditions must be acquired before fitting',
        allowed_conclusion='classification/screening of documented laboratory bearing states; no RUL or future fault claim'),
      dict(id='MOTOR-B',status='PROTOCOL_FIXED_NOT_TRAINED',research_question='Can past observed vibration features predict the future measured vibration indicator of an independent bearing?',
        physical_scope='PRONOSTIA accelerated bearing test rig; not road EV data',
        primary_target='log1p(centered horizontal vibration RMS at t+300 seconds)',
        secondary_target='time to the documented test endpoint, only after complete endpoints and censoring are audited',
        observation='completed 0.1-second vibration record, nominally every 10 seconds at 25600 Hz',
        planned_bearings=b_ids,input_features=['current and lagged horizontal/vertical RMS','kurtosis and crest factor','past-only slopes/variation','known rpm and radial load'],
        excluded_features=['future-normalized age or full lifetime','time to final sample as an input','future-smoothed indicator','test endpoint during inference'],
        baselines=['indicator persistence','local past-only linear trend'],models=['Ridge regression','Random Forest regression'],
        split=bfolds,temporal_rule='construct targets using verified timestamps, not file order alone; future target must remain within observed history; no fabricated negatives after truncation',
        metrics=['MAE/RMSE in indicator units and log units by bearing','error by operating condition','empirical interval coverage and width','baseline comparison'],
        acceptance='fix configuration before opening heldout outcomes; proposed useful improvement >=5% MAE against the best tuning baseline; honest negative results accepted as research output',
        current_data_gap='7534 vibration files inventoried; only 18 snapshots downloaded; complete trajectories required before forecast training',
        allowed_conclusion='future laboratory vibration-indicator prediction; RUL only after separate endpoint protocol; no EV failure probability')]
    dump(OUT/'motor_task_cards.json',cards);pd.DataFrame(checks).to_csv(OUT/'protocol_checks.csv',index=False)
    passports=[dict(source_id='PADERBORN',role='A condition monitoring',source='https://mb.uni-paderborn.de/en/kat/research/bearing-datacenter',license='CC BY-NC 4.0; cite Lessmeier et al. 2016 and Paderborn KAt-DataCenter',primary_sample_files=2,physical_ids=['K001','KA04'],measured_channels=sorted(channels.channel.unique()),unit_fields='empty in both audited MAT samples',nominal_high_rate_hz=64000,observed_high_rates_hz=channels[channels.raster=='HostService'].observed_rate_hz.unique().tolist(),metadata='nominal operating condition parsed from recording filename',future_degradation_labels='not established by repeated condition snapshots',fit_ready=False),
      dict(source_id='PRONOSTIA',role='B longitudinal prediction',creator='FEMTO-ST; IEEE PHM 2012 challenge',original_document_url='https://raw.githubusercontent.com/wkzs111/phm-ieee-2012-data-challenge-dataset/master/IEEEPHM2012-Challenge-Details.pdf',mirror='https://github.com/wkzs111/phm-ieee-2012-data-challenge-dataset',access_and_license='original challenge guide describes public release with attribution; explicit redistribution license not located in guide; source attribution retained',independent_learning_bearings=6,operating_conditions=[dict(rpm=1800,force_n=4000),dict(rpm=1650,force_n=4200),dict(rpm=1500,force_n=5000)],listed_vibration_files=s['pronostia_listed_vibration_files'],downloaded_vibration_files=18,rows=s['pronostia_verified_rows'],csv_schema=['hour','minute','second','microsecond','horizontal_acceleration','vertical_acceleration'],nominal_sampling_hz=25600,samples_per_record=2560,record_spacing_seconds=10,sampled_timestamp_cadence_verified=True,temperature='not used; original guide has contradictory sampling descriptions',endpoint='challenge stop criterion: vibration amplitude exceeding 20g; endpoint mapping still needs complete-history audit',fit_ready=False)]
    dump(OUT/'motor_dataset_passports.json',passports)
    dump(OUT/'motor_milestone_status.json',dict(current='C1 complete; C2 sample audit complete; full ingestion pending',C1='COMPLETE',C2='SAMPLE_AUDITED_FULL_INGESTION_PENDING',C3='NOT_STARTED',C4='NOT_STARTED',C5='NOT_STARTED',C6='AUDIT_REPORT_COMPLETE_FINAL_REPORT_PENDING',protocol_checks_passed=len(checks),sample_sources=s['verified_sample_source_files'],next='Acquire/extract the specified Paderborn cohort and full six PRONOSTIA learning histories; freeze feature tables, then run the locked split protocols.'))
    (ROOT/'requirements.txt').write_text('numpy==2.3.5\npandas==2.2.3\nscipy==1.17.0\nreportlab\npymupdf\n')
    (ROOT/'README_RU.md').write_text('''# HealthCar: электромотор - аудит данных и карточки задач

Статус: C1 завершён; C2 - образцы проверены, полная загрузка впереди. Модели A/B ещё не обучались. Подплан электромотора не объявляется завершённым.

## Что внутри
- Два исходных MATLAB-файла с университетского сервера Paderborn: здоровый K001 и повреждённый KA04.
- 18 исходных PRONOSTIA CSV: первая, средняя и последняя запись каждого из шести learning-подшипников, по 2560 строк.
- Реестр всех 7534 вибрационных файлов learning-набора, неизменяемые SHA деревьев и SHA скачанных файлов.
- `results/motor_dataset_passports.json`: два паспорта данных.
- `results/motor_task_cards.json`: две задачи и зафиксированные разбиения до обучения.
- `results/paderborn_channel_audit.csv`: каналы, времена, пропуски, размерности и пустые поля единиц.
- `results/pronostia_sample_audit.csv`: проверенные CSV и простые статистики образцов.
- `results/paderborn_sample_features.csv`: исполняемый пример извлечения признаков; это не обученная модель.
- `results/motor_milestone_status.json`: статусы C1-C6 без обнуления прошлого прогресса.

## Что выяснили
Paderborn подходит для состояния подшипника электропривода. Это внешний испытательный подшипник, не измеренная неисправность внутреннего подшипника тягового EV-мотора. Отдельные состояния не являются последовательной деградацией.
PRONOSTIA предоставляет другую экспериментальную задачу - продольные стендовые истории. В этой итерации прочитаны только образцы; прогнозирование на них не запускалось.
Поля Unit Paderborn пустые; raw torque имеет среднее, отличное от номинала M07. Масштаб и единицы не считаются подтверждёнными. Температура PRONOSTIA пока исключена из задач из-за противоречивого описания частоты в исходном руководстве.

## Запуск
```
python -m pip install -r requirements.txt
python scripts/audit_motor_sources.py
python scripts/build_motor_audit_package.py
```
Для извлечения архивного образца Paderborn нужен системный libarchive (на Windows потребуется установить его либо извлечь MAT стандартным архиватором). Исходные MAT/CSV уже включены, поэтому сборка отчёта и извлечение sample-признаков доступны без повторной загрузки. Аудит использует HTTP Range для получения только первого полного MAT-элемента, не целого архива; это явно записано в manifest.

## Следующий результат
Полные таблицы признаков для зафиксированной группы физических подшипников. После этого - baseline и модели на заранее записанных независимых группах; оценка обоих модулей и общий replay HealthCar.

## Источники
Paderborn University KAt-DataCenter; Lessmeier, Kimotho, Zimmer & Sextro (2016), Condition Monitoring of Bearing Damage in Electromechanical Drive Systems Using Motor Current Signals: A Benchmark Data Set for Data-Driven Classification. CC BY-NC 4.0 для данных.
FEMTO-ST / Nectoux et al. (2012), PRONOSTIA: An Experimental Platform for Bearings Accelerated Life Test. IEEE PHM 2012 guide; файлы из публичного зеркала wkzs111. Оригинальное руководство и публикация не включены в распространяемый ZIP; ссылки сохранены в паспорте.
''',encoding='utf8')
    # One current PDF prepends audit evidence to the historical component plan.
    pdfmetrics.registerFont(TTFont('DV','/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf'));pdfmetrics.registerFont(TTFont('DVB','/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf'));pdfmetrics.registerFontFamily('DV',normal='DV',bold='DVB',italic='DV',boldItalic='DVB')
    styles=getSampleStyleSheet();navy=colors.HexColor('#152A43');teal=colors.HexColor('#087F83');light=colors.HexColor('#EDF5F6')
    for n,size,lead,font in [('T',24,29,'DVB'),('H',13,18,'DVB'),('B',9.4,14,'DV'),('S',8,11.5,'DV')]:styles.add(ParagraphStyle(name=n,fontName=font,fontSize=size,leading=lead,textColor=navy,spaceAfter=8))
    def p(t,style='B'):return Paragraph(t,styles[style])
    def h(t):return p(t,'H')
    def table(head,rows,widths):
        t=Table([[p(str(x),'S') for x in row] for row in [head]+rows],colWidths=widths,hAlign='LEFT');t.setStyle(TableStyle([('BACKGROUND',(0,0),(-1,0),light),('VALIGN',(0,0),(-1,-1),'TOP'),('LEFTPADDING',(0,0),(-1,-1),8),('RIGHTPADDING',(0,0),(-1,-1),8),('TOPPADDING',(0,0),(-1,-1),7),('BOTTOMPADDING',(0,0),(-1,-1),7),('LINEBELOW',(0,0),(-1,0),1,teal),('LINEBELOW',(0,1),(-1,-1),.3,colors.HexColor('#D6E0E6'))]));return t
    def footer(c,doc):c.setFont('DV',8);c.drawString(50,31,'HealthCar | Motor subplan: data audit v2.1 | 19.10.2026');c.drawRightString(545,31,str(doc.page))
    story=[p('Электромотор','T'),p('Первый этап выполнения подплана: данные и протоколы'),h('Статус: C1 выполнен; C2 - аудит образцов завершён'),p('Получены реальные образцы двух источников. Подготовлены паспорта данных и карточки задач A/B. Полная загрузка, обучение, оценка моделей и интеграция остаются следующими этапами. Батарейная ветвь сохраняется отдельным выполненным исследованием.'),table(['Направление','Источник и задача','Что проверено'],[
     ('A. Health Monitoring','Paderborn: текущее состояние внешнего подшипника электропривода по фазным токам и вибрации.','Два исходных MAT из официальных архивов: K001 (здоровый) и KA04 (усталостное повреждение наружного кольца).'),
     ('B. Predictive Maintenance','PRONOSTIA: прогноз будущего вибрационного индикатора по истории одного подшипника.','18 исходных CSV из шести learning-историй; 46 080 строк. Файлы сверены с Git blob SHA публичного зеркала.')],[112,192,191]),h('1. Результат аудита Paderborn'),p('В каждом из двух MATLAB-файлов найдены семь каналов: два фазных тока, вибрация, скорость, момент, сила и температура модуля. Высокочастотные каналы содержат по 256 100 отсчётов; механические и температурные каналы имеют другие временные шкалы. Пропуски и немонотонное время в проверенных каналах не обнаружены.'),p('Поле Unit пустое. Масштаб raw torque пока не подтверждён: среднее не равно номиналу M07 из имени режима. Для контекста фиксируем номинальный режим файла; преобразование этого канала в Nm до уточнения не выполняем. Временные метки высокочастотного канала имеют джиттер.'),p('Для sample-признаков явно задана конвенция: первые 256 000 точек высокочастотного канала и номинальная частота 64 kHz, центрирование завершённой записи, RMS, kurtosis, crest factor и относительная спектральная энергия. Это подготовка входов, не обучение классификатора.'),p('Область: стендовый электропривод с внешним подшипниковым модулем. Применимость к внутренним узлам тягового электромотора EV требует отдельной проверки.','S')]
    story += [PageBreak(),h('2. Результат аудита PRONOSTIA'),p(f'Проверен полный файловый реестр learning-набора: <b>{s["pronostia_listed_vibration_files"]}</b> вибрационных записей шести физических подшипников. Для проверки схемы прочитаны первая, средняя и последняя записи каждой истории. Полные временные ряды ещё не скачаны.'),table(['Подшипник','Файлов вибрации','Режим: rpm / N'],[(r.bearing_id,int(r.acc_files),f'{int(r.rpm)} / {int(r.radial_force_n)}') for r in inventory.itertuples()],[155,165,175]),p('Все 18 CSV содержат 2 560 строк и шесть столбцов: время начала/отсчёта и две оси ускорения. Разделитель прочитан из файла; пропусков и нечисловых значений в проверенных записях нет. Сопоставление времён трёх выбранных записей с номерами файлов подтвердило шаг 10 секунд во всех шести историях.'),p('Номинальная частота вибрации по руководству - 25.6 kHz, длительность одной записи 0.1 секунды. Перерывы между записями сохраняются: это периодические короткие измерения, а не непрерывная запись 25.6 kHz в течение всего испытания.'),p('Температурную ветвь пока исключаем: руководство содержит противоречивые описания её частоты. Модель будущего индикатора использует вибрационные измерения. Предсказание RUL потребует отдельной проверки полных историй, конца испытания и усечённых наблюдений.'),h('3. Решение по данным'),p('Два источника сохраняют разные роли: Paderborn - подтверждённые текущие состояния; PRONOSTIA - продольная история. Они не сшиваются в один физический мотор. Нельзя считать повторные записи независимыми подшипниками или давать подзадаче мониторинга название прогнозирования отказа.'),p('Источники: Paderborn University KAt-DataCenter; Lessmeier et al., PHME 2016. PRONOSTIA / FEMTO-ST: IEEE PHM 2012 Challenge guide и публичное зеркало wkzs111. Ссылки, SHA и точные пути сохранены в source_manifest.json и motor_dataset_passports.json.','S')]
    story += [PageBreak(),h('4. Карточка MOTOR-A: мониторинг'),p('<b>Target:</b> здоровый подшипник / документированное естественное повреждение. Начальная группа: 6 здоровых и 6 повреждённых физических подшипников; искусственные дефекты зарезервированы для отдельной проверки. Варианты входа: только токи; только вибрация; их объединение.'),p('<b>Baseline:</b> большинство, порог RMS и логистическая регрессия. Кандидаты: SVM и Random Forest. Три заранее фиксированных внешних разбиения: по четыре тестовых подшипника; отдельные группы fit, tuning и calibration. Все записи одного подшипника остаются вместе.'),p('<b>Оценка:</b> macro F1 с балансом по подшипникам, recall повреждений, матрица ошибок и ошибки по режимам. Условия полезности и пороги фиксируются до открытия test. При отсутствии преимущества сохраняем baseline и отрицательный результат.'),h('5. Карточка MOTOR-B: прогнозирование'),p('<b>Первичный target:</b> log1p центрированного горизонтального RMS через 300 секунд. Признаки: текущие и прошлые вибрационные характеристики, причинные наклоны/вариации, известные обороты и нагрузка. Временной горизонт проверяется по timestamp, не только номеру файла.'),p('<b>Baseline:</b> persistence и локальный тренд. Кандидаты: Ridge и Random Forest. Шесть внешних проверок по отложенному подшипнику; fit, tuning и calibration используют другие физические объекты. Нормализация по будущей полной длительности ресурса запрещена.'),p('<b>Оценка:</b> MAE/RMSE по объектам и режимам, интервалы и сравнение с baseline. RUL выделяется в последующую задачу после проверки конечных событий. Нельзя подменять диагноз сегодняшнего дефекта прогнозом будущего.'),h('6. Ближайший рабочий пакет'),p('1. Получить записи зафиксированной группы Paderborn и полные шесть learning-историй PRONOSTIA. 2. Построить воспроизводимые таблицы признаков с исходными идентификаторами. 3. Проверить границы групп/времени. 4. Выполнить baseline и модели по сохранённым протоколам. 5. Перейти к replay и общему контракту HealthCar.'),p(f'<b>Проверено:</b> 20 файлов-образцов, 6 проверок временного шага PRONOSTIA, {len(checks)} проверок запланированных независимых ролей. <b>Не выполнено:</b> обучение, тестовая оценка моделей и интеграция моторной ветви. Полный подплан остаётся в работе.'),p('Далее сохранён первоначальный подплан v2.0 как архив. Актуальные статусы находятся в настоящем отчёте и motor_milestone_status.json.','S')]
    DOCS.mkdir(exist_ok=True);temp=DOCS/'Motor_Audit_Section.pdf'
    SimpleDocTemplate(str(temp),pagesize=A4,leftMargin=50,rightMargin=50,topMargin=42,bottomMargin=60,title='HealthCar Motor Subplan - Data Audit v2.1',author='HealthCar').build(story,onFirstPage=footer,onLaterPages=footer)
    pdf=fitz.open(temp);assert len(pdf)==3,len(pdf)
    archive=ROOT/'sources/Motor_Subplan_Archive_v2.0.pdf'
    if not archive.exists():shutil.copy2(BASE/'output/pdf/02_HealthCar_Motor_Subplan_RU.pdf',archive)
    pdf.insert_pdf(fitz.open(archive));final=DOCS/'02_HealthCar_Motor_Subplan_RU.pdf';pdf.save(final);temp.unlink()
    qa=BASE/'tmp/motor_qa';qa.mkdir(exist_ok=True)
    for i,page in enumerate(pdf):page.get_pixmap(matrix=fitz.Matrix(.8,.8)).save(qa/f'page_{i+1}.png')
    from PIL import Image,ImageDraw
    sheet=Image.new('RGB',(960,460),'#dbe4e9')
    for i in range(3):
        im=Image.open(qa/f'page_{i+1}.png');im.thumbnail((300,430));sheet.paste(im,(i*320+10,10))
    sheet.save(qa/'contact.png')
    # Keep the copyrighted source guide as internal research only; ship links.
    # JSON tree manifests and raw measured samples retain their original provenance.
    files=[p for p in ROOT.rglob('*') if p.is_file() and '__pycache__' not in str(p) and not (p.parent==ROOT/'sources' and p.suffix=='.pdf' and p.name!='Motor_Subplan_Archive_v2.0.pdf') and p.name!='EVIDENCE_SHA256.json']
    dump(ROOT/'EVIDENCE_SHA256.json',{str(p.relative_to(ROOT)):hashlib.sha256(p.read_bytes()).hexdigest() for p in sorted(files)})
    archive_out=BASE/'output/HealthCar_Motor_Data_Audit_Package.zip'
    with zipfile.ZipFile(archive_out,'w',zipfile.ZIP_DEFLATED) as z:
        for path in sorted(files+[ROOT/'EVIDENCE_SHA256.json']):z.write(path,'HealthCar_Motor/'+str(path.relative_to(ROOT)))
    with zipfile.ZipFile(archive_out) as z:assert z.testzip() is None
    print(json.dumps(dict(pdf=str(final),pdf_pages=len(pdf),package=str(archive_out),package_bytes=archive_out.stat().st_size,status='C1 complete; C2 sample audited; models not trained'),ensure_ascii=False))
if __name__=='__main__':main()
