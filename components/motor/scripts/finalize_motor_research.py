"""Export the executed motor-bearing research milestone without changing locked models."""
from pathlib import Path
import json,hashlib,zipfile,shutil,platform
import numpy as np,pandas as pd,scipy,sklearn,joblib,matplotlib
from reportlab.platypus import SimpleDocTemplate,Paragraph,Table,TableStyle,PageBreak
from reportlab.lib.styles import getSampleStyleSheet,ParagraphStyle
from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
import fitz

ROOT=Path(__file__).resolve().parents[1];BASE=ROOT.parent;OUT=ROOT/'results';M=OUT/'models';DOCS=ROOT/'docs'
def dump(p,x):p.write_text(json.dumps(x,ensure_ascii=False,indent=2,allow_nan=False,default=str),encoding='utf8')
def main():
    s=json.loads((M/'motor_execution_summary.json').read_text());qa=json.loads((M/'verification_summary.json').read_text())
    a=pd.read_csv(M/'A_by_regime.csv');ac=pd.read_csv(M/'A_model_comparison.csv');b=pd.read_csv(M/'B_model_comparison.csv');bp=pd.read_csv(M/'B_heldout_forecasts.csv')
    af=pd.read_csv(OUT/'full_ingestion/paderborn_features.csv');bf=pd.read_csv(OUT/'full_ingestion/pronostia_features.csv')
    a_all=a[a.condition=='ALL'];bselected=b[b.selected];bbase=b[b.best_tuning_baseline];bml=b[b.best_tuning_ml]
    comparison=dict(A_selected_pooled_by_branch=a_all.to_dict('records'),
        A_mean_fold_f1=[dict(branch=branch,selected=float(g[g.selected].test_macro_f1.mean()),tuning_selected_baseline=float(g[g.best_tuning_baseline].test_macro_f1.mean()),tuning_selected_ml=float(g[g.best_tuning_ml].test_macro_f1.mean())) for branch,g in ac.groupby('branch')],
        B_mean_bearing_selected_mae_log=float(bselected.test_mae_log.mean()),B_mean_bearing_baseline_mae_log=float(bbase.test_mae_log.mean()),
        B_mean_bearing_ml_mae_log=float(bml.test_mae_log.mean()),B_relative_selected_change_vs_baseline=float(bselected.test_mae_log.mean()/bbase.test_mae_log.mean()-1),
        B_mean_bearing_interval_coverage=s['B']['mean_bearing_coverage'])
    dump(M/'decision_summary.json',comparison)
    statuses=dict(status='MOTOR_BEARING_RESEARCH_EXPERIMENTS_EXECUTED',
        C1='COMPLETE_FIXED_TWO_TASKS',C2='COMPLETE_SELECTED_COHORT_INGESTION_WITH_QC',
        C3='EXECUTED_HELDOUT_BEARING_STATE_CLASSIFICATION',C4='EXECUTED_300S_INDICATOR_FORECAST_NEGATIVE_ML_COMPARISON',
        C5='RESEARCH_REPLAY_AND_SHARED_CONTRACT_CHECKED',C6='REPORT_AND_REPRODUCIBLE_PACKAGE_COMPLETE',
        deployment_status='NOT_VALIDATED_FOR_EV_TRACTION_MOTOR',
        inference_scope='Paderborn external laboratory bearing state; separate PRONOSTIA future vibration indicator',
        remaining=['new independent evidence for EV-domain transfer','improve model selection with source-only development and a new untouched test','prospective alert evaluation','RUL requires separate endpoint protocol'],
        useful_improvement_B_criterion_met=False,
        A_note='vibration evidence stronger than current-only or simple fusion; tiny independent-bearing sample and unstable fold results',
        B_note='do not promote the ML selection procedure: tuned simple baselines had lower mean heldout error; nominal 90% intervals undercovered')
    dump(OUT/'motor_milestone_status.json',statuses)
    dump(OUT/'motor_task_execution_status.json',dict(protocol_is_immutable=True,task_cards_sha256=hashlib.sha256((OUT/'motor_task_cards.json').read_bytes()).hexdigest(),MOTOR_A='EXECUTED_RESEARCH_ONLY',MOTOR_B='EXECUTED_RESEARCH_ONLY_ML_DID_NOT_BEAT_BASELINE'))
    dump(OUT/'healthcar_component_registry.json',dict(battery='chosen research subplan experiments completed; separate road monitoring and lab capacity forecasts',motor=statuses['status'],inverter='planned',thermal='planned',charging='planned'))
    refs=ROOT/'reference';refs.mkdir(exist_ok=True)
    for name in ['paderborn_full_manifest.json','pronostia_full_manifest.json']:
        shutil.copy2(OUT/'full_ingestion'/name,refs/('frozen_'+name))
    dump(refs/'source_checkout.json',dict(repository='https://github.com/wkzs111/phm-ieee-2012-data-challenge-dataset.git',commit='577c77f1d8d284e2eadc8e17fe49d58907d7ad01',sparse_path='Learning_set',source_blob_verification='all 7534 vibration source files compared against the archived directory trees'))
    versions=dict(python=platform.python_version(),numpy=np.__version__,pandas=pd.__version__,scipy=scipy.__version__,scikit_learn=sklearn.__version__,joblib=joblib.__version__,matplotlib=matplotlib.__version__)
    dump(OUT/'runtime_versions.json',versions)
    (ROOT/'requirements.txt').write_text('\n'.join(['numpy=='+np.__version__,'pandas=='+pd.__version__,'scipy=='+scipy.__version__,'scikit-learn=='+sklearn.__version__,'joblib=='+joblib.__version__,'matplotlib=='+matplotlib.__version__,'reportlab','pymupdf'])+'\n')
    (ROOT/'README_RU.md').write_text(f'''# HealthCar: выполненные эксперименты моторной ветви

19 октября 2026. Статус: MOTOR_BEARING_RESEARCH_EXPERIMENTS_EXECUTED.

## Данные и выполненная работа
Paderborn: полностью загружены 12 выбранных университетских архивов; 960 исходных записей. По заранее заданной конвенции 256000 отсчётов исключены 8 коротких записей. Получены {len(af)} строки признаков, 12 физических подшипников, 4 режима.
PRONOSTIA: sparse-checkout полного Learning_set, commit 577c77f1d8d284e2eadc8e17fe49d58907d7ad01. Все 7534 вибрационных CSV сверены с Git blob SHA. Две записи Bearing1_1 (acc_02121.csv и acc_02122.csv) исключены из временной модели из-за неверного clock; разрыв сохранён. Получены {len(bf)} валидные записи; без дополнения/подмены времени.

## Результаты
A: токи macro F1 {float(a_all[a_all.branch=='currents'].macro_f1.iloc[0]):.3f}; вибрация {float(a_all[a_all.branch=='vibration'].macro_f1.iloc[0]):.3f}; объединение {float(a_all[a_all.branch=='fusion'].macro_f1.iloc[0]):.3f}. Метрики объединены по отложенным записям с равным весом подшипников. Это классификация текущего стендового состояния, не прогноз отказа EV.
B: прогноз log1p горизонтального RMS на 300 секунд. Средняя по шести тестовым подшипникам MAE процедуры выбора {comparison['B_mean_bearing_selected_mae_log']:.5f}; baseline, выбранный по tuning, {comparison['B_mean_bearing_baseline_mae_log']:.5f}. ML не продвигается как улучшение. Эмпирическое покрытие интервалов {100*s['B']['mean_bearing_coverage']:.1f}% при номинальных 90%.
{qa['total_passed']} проверок прошли. Результаты отрицательных сравнений и недопокрытие сохранены, test не использован для повторной настройки.

## Повторить обучение и проверки без сетевой загрузки
Таблицы признаков и все исходные идентификаторы/хеши включены:
```
python -m pip install -r requirements.txt
python scripts/train_motor_models.py
python scripts/verify_motor_execution.py
```
Проверка общей схемы с батарейной ветвью выполняется дополнительно, если её папка существует рядом. Без соседнего проекта остальные проверки самостоятельны.
Чтобы обновить итоговый отчёт после повторного запуска: `python scripts/finalize_motor_research.py`.

## Повторить извлечение из исходных измерений
Полные архивы и 592 MB исходных PRONOSTIA CSV были прочитаны при этом выполнении, но не дублируются в ZIP. Сохранены архивные SHA256, SHA всех записей/деревьев и исходные sample-файлы.
```
git clone --filter=blob:none --no-checkout https://github.com/wkzs111/phm-ieee-2012-data-challenge-dataset.git pronostia_source
git -C pronostia_source sparse-checkout set --cone Learning_set
git -C pronostia_source checkout 577c77f1d8d284e2eadc8e17fe49d58907d7ad01
python scripts/ingest_motor_cohorts.py --pronostia-learning pronostia_source/Learning_set
```
Для чтения Paderborn RAR нужен системный libarchive; этап извлечения тестировался в Linux. Повторное обучение по включённым таблицам не требует libarchive или исходных архивов. После повторного получения источников сравнить хеши с `reference/frozen_paderborn_full_manifest.json` и архивными Git деревьями.

## Основные результаты и ограничения
- `results/models/A_model_comparison.csv`, `A_by_regime.csv`, `A_heldout_replay.csv`: все кандидаты, группы и текущие состояния.
- `results/models/B_model_comparison.csv`, `B_heldout_forecasts.csv`: все baseline/ML, ошибки и интервалы будущего индикатора.
- `results/models/motor_events.jsonl`: {s['events']} выводов в общем контракте HealthCar; дорожные/лабораторные объекты разных источников не смешиваются.
- `results/models/execution_protocol.json`: параметры до оценки test; `motor_task_cards.json` - сохранённый исходный протокол, его исторический NOT_TRAINED не является текущим статусом.
- `results/motor_milestone_status.json`: актуальный статус. Скрипт `build_motor_audit_package.py` относится к предыдущему этапу аудита; текущий выпуск собирается `finalize_motor_research.py`.
- Пустые unit-поля Paderborn и масштаб raw torque остаются явно отмеченными. В модели используются source-scale признаки, а режим задан номиналом имени файла.
- Paderborn представляет внешний подшипник стендового электропривода. PRONOSTIA - другой ускоренный стенд. Перенос на тяговые электромоторы EV не подтверждён.
- Будущий вибрационный индикатор не равен RUL или вероятности поломки. Такие значения не создаются искусственно.
- Всего 12 и 6 независимых подшипников. Большое число записей не увеличивает число физических объектов. Численные интервалы не гарантируют покрытие новых объектов.

## Источники
Paderborn University KAt-DataCenter; Lessmeier, Kimotho, Zimmer & Sextro (2016), Condition Monitoring of Bearing Damage in Electromechanical Drive Systems Using Motor Current Signals. Данные CC BY-NC 4.0, с обязательной атрибуцией.
FEMTO-ST / Nectoux et al. (2012), PRONOSTIA. IEEE PHM 2012 Challenge guide; публичное зеркало wkzs111, commit указан выше. Ссылки и происхождение сохранены в паспортах; новый blanket license чужим данным не назначается.
''',encoding='utf8')
    pdfmetrics.registerFont(TTFont('DV','/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf'));pdfmetrics.registerFont(TTFont('DVB','/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf'));pdfmetrics.registerFontFamily('DV',normal='DV',bold='DVB',italic='DV',boldItalic='DVB')
    styles=getSampleStyleSheet();navy=colors.HexColor('#152A43');teal=colors.HexColor('#087F83');light=colors.HexColor('#EDF5F6')
    for name,size,lead,font in [('T',24,29,'DVB'),('H',13,18,'DVB'),('B',9.2,13.7,'DV'),('S',8,11.3,'DV')]:styles.add(ParagraphStyle(name=name,fontName=font,fontSize=size,leading=lead,textColor=navy,spaceAfter=8))
    def p(t,style='B'):return Paragraph(t,styles[style])
    def h(t):return p(t,'H')
    def table(head,rows,widths):
        t=Table([[p(str(x),'S') for x in row] for row in [head]+rows],colWidths=widths,hAlign='LEFT');t.setStyle(TableStyle([('BACKGROUND',(0,0),(-1,0),light),('VALIGN',(0,0),(-1,-1),'TOP'),('LEFTPADDING',(0,0),(-1,-1),8),('RIGHTPADDING',(0,0),(-1,-1),8),('TOPPADDING',(0,0),(-1,-1),7),('BOTTOMPADDING',(0,0),(-1,-1),7),('LINEBELOW',(0,0),(-1,0),1,teal),('LINEBELOW',(0,1),(-1,-1),.3,colors.HexColor('#D6E0E6'))]));return t
    def footer(c,doc):c.setFont('DV',8);c.drawString(50,31,'HealthCar | Motor-bearing research v2.2 | 19.10.2026');c.drawRightString(545,31,str(doc.page))
    story=[p('Электромотор','T'),p('Выполненные эксперименты по подшипникам электропривода'),h('Статус: обе исследовательские задачи выполнены'),p('После аудита образцов получены полные выбранные данные, построены признаки, обучены baseline и ML-модели, проведена отложенная оценка и выполнен последовательный replay. Результаты относятся к двум лабораторным подзадачам моторной ветви; применимость к тяговому мотору EV ещё не установлена.'),table(['Пакет','Фактический результат'],[
      ('C1. Постановка','Сохранены две карточки и исходные разбиения по физическим подшипникам; target и критерии не заменялись после test.'),
      ('C2. Данные','12 полных архивов Paderborn и все 7 534 PRONOSTIA вибрационные записи прочитаны. Исключения задокументированы до обучения.'),
      ('C3. Мониторинг','Три входных ветви, пять методов, три внешних разбиения. Состояния проверены на целиком отложенных подшипниках.'),
      ('C4. Прогноз','Четыре метода и шесть отложенных подшипников. Горизонт - 300 секунд по проверенному времени; ML уступил baseline.'),
      ('C5. Интеграция','Последовательный расчёт, исследовательские сообщения и общий контракт HealthCar. Вероятность отказа не выдумывается.'),
      ('C6. Отчёт','CSV, модели, протоколы, хеши источников, проверки и команды повторного запуска включены в пакет.')],[110,385]),h('Контроль качества полной загрузки'),p(f'Paderborn: из 960 записей восемь короче заранее заданных 256 000 отсчётов. Они исключены без padding; осталось <b>{len(af)}</b> записей всех 12 объектов и четырёх режимов.'),p(f'PRONOSTIA: 7 534 CSV сверены с Git blob SHA. В Bearing1_1 файлы acc_02121.csv и acc_02122.csv имеют ошибочное время. Они помещены в журнал исключений; осталось <b>{len(bf)}</b> записей. Разрыв сохранён, признаки не строятся через него, будущий target ищется по timestamp.'),p('Протокол обработки Paderborn сохраняет номинальные 64 kHz и source-scale признаки. Пустые поля единиц и масштаб raw torque не объявляются исправленными; рабочий режим берётся из имени файла.','S')]
    story += [PageBreak(),h('1. Health Monitoring: текущие состояния'),p('Target - документированное здоровое/повреждённое состояние внешнего подшипникового модуля электропривода. Группа: шесть здоровых и шесть подшипников с естественными повреждениями после ускоренных испытаний. Искусственные дефекты в основную группу не включены.'),p('В каждом из трёх внешних разбиений четыре подшипника используются только для test; fit, tuning и calibration разделены по другим объектам. Сравнены majority, RMS threshold, Logistic Regression, RBF SVM и Random Forest. Модель выбирается по tuning; порог - по отдельной calibration-группе.'),table(['Входы','Macro F1','Recall повреждений'],[(str(r.branch),f'{r.macro_f1:.3f}',f'{r.damage_recall:.3f}') for r in a_all.itertuples()],[225,120,150]),p('Метрики таблицы объединяют все отложенные записи с равным весом каждого физического подшипника. Они не означают долю обнаруженных будущих отказов. Вибрационная ветвь оказалась сильнее токовой и простого объединения признаков.'),h('Сравнение методов и устойчивость'),table(['Входы','Выбранная процедура','Baseline по tuning','ML по tuning'],[(r['branch'],f'{r["selected"]:.3f}',f'{r["tuning_selected_baseline"]:.3f}',f'{r["tuning_selected_ml"]:.3f}') for r in comparison['A_mean_fold_f1']],[125,125,125,120]),p('Вторая таблица показывает среднюю macro F1 трёх внешних разбиений; её агрегирование отличается от первой. Выбор модели и порога нестабилен: отдельные сложные модели ухудшают результат, а добавление каналов само по себе не помогает. Преимущество во всех режимах или на новых EV не заявляется.'),p('Replay повторяет классификацию каждого завершённого исходного измерения. Для сообщений проверена политика 2 из последних 3 флагов, cooldown 60 секунд и сброс через большие разрывы внутри одного объекта/режима. Это ретроспективная исследовательская последовательность записей; не измерение частоты тревог в дорожной эксплуатации.'),p('Подробности: A_model_comparison.csv, A_by_regime.csv, A_heldout_replay.csv и bearing-balanced confusion matrices. В test каждого разбиения нет записей объектов его обучения или калибровки.','S')]
    btable=[]
    for bearing,z in b.groupby('test_bearing',sort=True):
        x=z[z.selected].iloc[0];base=z[z.best_tuning_baseline].iloc[0]
        btable.append((bearing,x.model,f'{x.test_mae_log:.4f}',f'{base.test_mae_log:.4f}'))
    story += [PageBreak(),h('2. Predictive Maintenance: будущий индикатор'),p('Target - log1p центрированного горизонтального RMS через 300 секунд. Используются только текущие и предыдущие вибрационные характеристики, причинные лаги/наклоны, обороты и нагрузка. Нормализация по будущей полной длительности испытания отсутствует.'),p('Шесть внешних экспериментов исключают тестовый подшипник из обучения, tuning и калибровки. Сравнены persistence, локальный тренд, Ridge и Random Forest. После выбора по tuning модель переобучается на fit+tuning; отдельный подшипник калибрует эмпирический интервал.'),table(['Отложенный объект','Выбранный метод','MAE log','Baseline MAE log'],btable,[130,145,105,115]),p(f'<b>Средняя MAE по объектам:</b> выбранная процедура {comparison["B_mean_bearing_selected_mae_log"]:.5f}; baseline, выбранный по tuning, {comparison["B_mean_bearing_baseline_mae_log"]:.5f}; ML-кандидат по tuning {comparison["B_mean_bearing_ml_mae_log"]:.5f}. Процедура выбора хуже baseline примерно на {100*comparison["B_relative_selected_change_vs_baseline"]:.1f}%. Заданный критерий улучшения на 5% не выполнен.'),p(f'<b>Интервалы:</b> среднее покрытие по подшипникам {100*s["B"]["mean_bearing_coverage"]:.1f}% при номинальных 90%; средняя ширина {s["B"]["mean_interval_width_log"]:.3f} в log-шкале. Недопокрытие сохранено как ограничение. Разные режимы и временная зависимость не позволяют обещать номинальную точность.'),h('Исследовательское решение'),p('Сложную процедуру не продвигаем как доказанное улучшение. Сохраняем сильный простой baseline и полный отрицательный результат сравнения. Для новой итерации нужны развитие методов на source-данных и новый нетронутый тест; текущие test-результаты не используются для повторной настройки.'),p('Это прогноз измеряемой будущей вибрации. Он не является оценкой RUL, вероятностью поломки или диагнозом дорожного электромотора. Конечные испытательные события и перенос в EV выделяются в самостоятельные задачи.'),p('Подробности: B_causal_samples.csv, B_model_comparison.csv, B_heldout_forecasts.csv; ошибки в исходной RMS-шкале и по каждому подшипнику сохранены вместе с log-метриками.','S')]
    story += [PageBreak(),h('3. Проверки, replay и общий HealthCar'),p(f'<b>{qa["total_passed"]} проверок пройдены:</b> {qa["core_checks"]} проверок выполнения и {qa["independent_checks"]} независимых проверок. Метрики пересчитаны из CSV; причинные признаки независимо построены векторными операциями и сопоставлены с последовательной реализацией.'),table(['Проверка','Подтверждение'],[
      ('Физические группы','Роли fit/tuning/calibration/test не пересекаются в каждом внешнем эксперименте.'),('Последовательный расчёт','Пакетные и поштучные решения совпадают; префикс воспроизводит начало полного прогноза.'),('Будущие данные','Изменение будущих измерений не меняет прошлые входные признаки.'),('Ошибки входа','Пропуски, отрицательный RMS, повтор времени и разрыв приводят к отказу от расчёта по недостаточной истории.'),('Независимая проверка','F1 и MAE пересчитаны; векторные лаги/цели совпали с потоковыми.'),('Контракт системы','Схема motor_events.jsonl совпала со схемой батарейной ветви; физические источники разделены.')],[145,350]),p(f'В общем формате сохранено <b>{s["events"]}</b> результатов. У каждого указаны объект, источник, задача, время, горизонт, значение/класс, единицы, неопределённость, качество и версия модели. Fault probability остаётся null; лабораторные данные не приписываются автомобилю.'),h('4. Что завершено и что остаётся'),p('<b>Выполнены:</b> выбранные стендовые исследования текущего состояния подшипника и будущего вибрационного индикатора, сравнения, replay и воспроизводимый отчёт. Выполнение исследования не означает достижение полезного улучшения ML: для задачи B оно не получено.'),p('<b>Открыто:</b> подтверждение применимости к тяговым электромоторам EV, prospective-проверка предупреждений, отдельный протокол RUL и улучшение моделей с новым независимым тестом. Полноценная диагностика всех узлов электромотора не заявляется.'),p('Повторный запуск: python scripts/train_motor_models.py; python scripts/verify_motor_execution.py. Таблицы признаков включены; извлечение из всех исходников доступно отдельным скриптом. В следующих страницах - исходный план v2.0 как архив. Актуальные статусы: motor_milestone_status.json.','S')]
    DOCS.mkdir(exist_ok=True);temp=DOCS/'Motor_Research_Section.pdf'
    SimpleDocTemplate(str(temp),pagesize=A4,leftMargin=50,rightMargin=50,topMargin=42,bottomMargin=60,title='HealthCar Motor-bearing Research Results v2.2',author='HealthCar').build(story,onFirstPage=footer,onLaterPages=footer)
    pdf=fitz.open(temp);assert len(pdf)==4,len(pdf)
    pdf.insert_pdf(fitz.open(ROOT/'sources/Motor_Subplan_Archive_v2.0.pdf'))
    final=DOCS/'02_HealthCar_Motor_Subplan_RU.pdf';pdf.save(final);temp.unlink()
    qa_dir=BASE/'tmp/motor_results_qa';qa_dir.mkdir(exist_ok=True)
    for i,page in enumerate(pdf):page.get_pixmap(matrix=fitz.Matrix(.85,.85)).save(qa_dir/f'page_{i+1}.png')
    from PIL import Image
    sheet=Image.new('RGB',(1240,460),'#dbe4e9')
    for i in range(4):
        im=Image.open(qa_dir/f'page_{i+1}.png');im.thumbnail((295,435));sheet.paste(im,(i*310+7,8))
    sheet.save(qa_dir/'contact.png')
    files=[p for p in ROOT.rglob('*') if p.is_file() and '__pycache__' not in str(p) and not (p.parent==ROOT/'sources' and p.suffix=='.pdf' and p.name!='Motor_Subplan_Archive_v2.0.pdf') and p.name!='EVIDENCE_SHA256.json']
    dump(ROOT/'EVIDENCE_SHA256.json',{str(p.relative_to(ROOT)):hashlib.sha256(p.read_bytes()).hexdigest() for p in sorted(files)})
    archive=BASE/'output/HealthCar_Motor_Research_Experiments_Package.zip'
    with zipfile.ZipFile(archive,'w',zipfile.ZIP_DEFLATED) as z:
        for pth in sorted(files+[ROOT/'EVIDENCE_SHA256.json']):z.write(pth,'HealthCar_Motor/'+str(pth.relative_to(ROOT)))
    with zipfile.ZipFile(archive) as z:
        assert z.testzip() is None
        for rel,digest in json.loads(z.read('HealthCar_Motor/EVIDENCE_SHA256.json')).items():assert hashlib.sha256(z.read('HealthCar_Motor/'+rel)).hexdigest()==digest
    print(json.dumps(dict(pdf=str(final),pages=len(pdf),package=str(archive),bytes=archive.stat().st_size,checks=qa['total_passed'],status=statuses['status']),ensure_ascii=False))
if __name__=='__main__':main()
