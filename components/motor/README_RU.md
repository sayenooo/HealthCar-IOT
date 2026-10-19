# HealthCar: выполненные эксперименты моторной ветви

19 октября 2026. Статус: MOTOR_BEARING_RESEARCH_EXPERIMENTS_EXECUTED.

## Данные и выполненная работа
Paderborn: полностью загружены 12 выбранных университетских архивов; 960 исходных записей. По заранее заданной конвенции 256000 отсчётов исключены 8 коротких записей. Получены 952 строки признаков, 12 физических подшипников, 4 режима.
PRONOSTIA: sparse-checkout полного Learning_set, commit 577c77f1d8d284e2eadc8e17fe49d58907d7ad01. Все 7534 вибрационных CSV сверены с Git blob SHA. Две записи Bearing1_1 (acc_02121.csv и acc_02122.csv) исключены из временной модели из-за неверного clock; разрыв сохранён. Получены 7532 валидные записи; без дополнения/подмены времени.

## Результаты
A: токи macro F1 0.631; вибрация 0.748; объединение 0.619. Метрики объединены по отложенным записям с равным весом подшипников. Это классификация текущего стендового состояния, не прогноз отказа EV.
B: прогноз log1p горизонтального RMS на 300 секунд. Средняя по шести тестовым подшипникам MAE процедуры выбора 0.04732; baseline, выбранный по tuning, 0.04069. ML не продвигается как улучшение. Эмпирическое покрытие интервалов 81.8% при номинальных 90%.
73 проверок прошли. Результаты отрицательных сравнений и недопокрытие сохранены, test не использован для повторной настройки.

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
- `results/models/motor_events.jsonl`: 8449 выводов в общем контракте HealthCar; дорожные/лабораторные объекты разных источников не смешиваются.
- `results/models/execution_protocol.json`: параметры до оценки test; `motor_task_cards.json` - сохранённый исходный протокол, его исторический NOT_TRAINED не является текущим статусом.
- `results/motor_milestone_status.json`: актуальный статус. Скрипт `build_motor_audit_package.py` относится к предыдущему этапу аудита; текущий выпуск собирается `finalize_motor_research.py`.
- Пустые unit-поля Paderborn и масштаб raw torque остаются явно отмеченными. В модели используются source-scale признаки, а режим задан номиналом имени файла.
- Paderborn представляет внешний подшипник стендового электропривода. PRONOSTIA - другой ускоренный стенд. Перенос на тяговые электромоторы EV не подтверждён.
- Будущий вибрационный индикатор не равен RUL или вероятности поломки. Такие значения не создаются искусственно.
- Всего 12 и 6 независимых подшипников. Большое число записей не увеличивает число физических объектов. Численные интервалы не гарантируют покрытие новых объектов.

## Источники
Paderborn University KAt-DataCenter; Lessmeier, Kimotho, Zimmer & Sextro (2016), Condition Monitoring of Bearing Damage in Electromechanical Drive Systems Using Motor Current Signals. Данные CC BY-NC 4.0, с обязательной атрибуцией.
FEMTO-ST / Nectoux et al. (2012), PRONOSTIA. IEEE PHM 2012 Challenge guide; публичное зеркало wkzs111, commit указан выше. Ссылки и происхождение сохранены в паспортах; новый blanket license чужим данным не назначается.
