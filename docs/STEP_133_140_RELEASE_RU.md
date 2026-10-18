# HealthCar | Iteration 20 — BDAPP release engineering

**Step 133 — Freeze evidence.** Сначала зафиксировали сохранённые итоги Iteration 19; не заявляли повторную обработку недоступных raw источников.

**Step 134 — Select defensible scope.** Module A = реальная эксплуатационная мощность BMW i3. Module B = будущая лабораторная SOH, экспериментальная неопределённость и пороговые сигналы. Никакой единой модели отказов EV не существует.

**Step 135 — Curate repository.** В отдельном каталоге собраны основные скрипты, 5 выполненных ноутбуков, 5 ключевых директорий результатов, source modules, focused tests, README и документация. Исходный архив всех 19 итераций не изменён.

**Step 136 — Evidence-based reporting.** Подготовлена английская research paper PDF с исходными метриками и источниками; результаты не пересчитаны по вымышленным данным.

**Step 137 — Defense deck.** Создана редактируемая презентация PowerPoint с исследовательским вопросом, дизайном оценки, графиками, основными числами и ограничениями.

**Step 138 — Reproducibility.** В README добавлены команды Windows и пояснения к missing source CSV. GitHub Actions CI проверяет строгие тесты и аудит на двух версиях Python.

**Step 139 — Final checks.** В отдельном распакованном release запускаются audit + focused pytest. Комплект снабжён SHA256 manifest, ZIP проверяется на ошибки.

**Step 140 — Release status.** GitHub-ready snapshot подготовлен локально; реальный удалённый GitHub-репозиторий **не был изменён**. До публикации необходимо выбрать лицензию на исходный код и проверить права на каждый производный dataset.

**Open scientific gap:** для настоящего EV fault prediction нужны longitudinal BMS данные + подтверждённые отказы одной и той же машины. Это исследование не является готовым safety-critical продуктом.
