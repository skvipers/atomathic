# Карта Atomathic для агентов

Atomathic исследует, как из локальных правил возникают устойчивые структуры,
измерения и вычисления. Обсуждение и исследовательские заметки ведём по-русски.

## С чего начать

1. [README](README.md) объясняет запуск. [Путеводитель](docs/GUIDE.md) связывает опыты с экранами лаборатории.
2. Найдите тему в [каталоге статей](docs/README.md) и вопрос в [журнале](ROADMAP.md).
   Записи сгруппированы по темам. Последняя строка файла может относиться к раннему опыту.
3. [Итоги 17 декабря](docs/2026-12-17.md) связывают опыты с ошибками и глубиной.
   [Итоги 16 декабря](docs/2026-12-16.md) дают контекст веток сигналов и программ.
   [План применений](docs/APPLICATIONS.md) описывает шесть направлений и контрольные опыты.
   Текущий статус каждого вопроса сверяйте по номеру R со статьёй и тестом.

```powershell
rg -n 'R601\b' ROADMAP.md docs
rg -n '^- \[ \] ' ROADMAP.md
```

## Куда идти по задаче

| Тема | Начать здесь | Код |
| --- | --- | --- |
| Первые обмены, рождение частиц | [Исходный эксперимент](README.ru.md#исходный-эксперимент) | [atomathic.py](atomathic.py) |
| Парные правила, атлас, проекции и размерность | [Атлас](docs/models/ATLAS.md) · [Объединение](docs/models/RESEARCH.md) · [Геометрия](docs/models/GEOMETRY.md) | [models](experiments/models/) |
| Местное время, наблюдатели, выбор измерений | [Часы](docs/observers/CLOCK.md) · [Сложность](docs/observers/COMPLEXITY.md) | [observers](experiments/observers/) |
| Команды людей и ИИ, распределение задач | [Atomathic Workspace](docs/workspace/README.md) | [workspace](experiments/workspace/) · [Очереди](experiments/observers/workflow.py) |
| Очереди на графах, память, Фибоначчи | [Логика](docs/logic/LOGIC.md) · [Лента](docs/logic/TAPE.md) | [logic](experiments/logic/) |
| Вложенные ленты, адреса и диагностика | [Декодер](docs/logic/NESTED_DECODE.md) · [Пороги](docs/logic/NESTED_THRESHOLD.md) · [Ненадёжные сверки](docs/logic/NESTED_NOISY.md) | [Индекс](experiments/logic/nested_frontier.py) · [Интерфейс](web/diagnosis.js) |
| Средняя цена и распределение порогов | [Три способа выбора](docs/logic/NESTED_MEAN.md) · [Медиана](docs/logic/NESTED_MEAN_MEDIAN.md) · [Контрольный сбой](docs/logic/NESTED_MEAN_WORK.md) · [Предел](docs/logic/NESTED_MEAN_RATE.md) | [Формула](experiments/logic/nested_mean.py) · [Три момента](experiments/logic/nested_mean_work.py) · [Сертификат](native/nested_mean_rate.cpp) |
| Достигнутые значения ущерба и младшие биты | [Оценки](docs/logic/NESTED_MEAN_BOUNDS.md) · [Окна](docs/logic/NESTED_MEAN_WINDOWS.md) · [Остатки](docs/logic/NESTED_MEAN_RESIDUES.md) · [Происхождение порога](docs/logic/NESTED_MEAN_RESOLUTION.md) | [Выборка](native/nested_mean_windows.cpp) · [Сводка](experiments/logic/nested_mean_windows.py) · [Точный подсчёт](experiments/logic/nested_mean_resolution.py) |
| Две ошибки, раунды, защита архива | [Две ошибки](docs/logic/NESTED_PAIRS.md) · [Цена двух пакетов](docs/logic/NESTED_PAIR_GRID.md) · [Надёжность](docs/logic/NESTED_PAIR_RELIABILITY.md) | [Пакеты](experiments/logic/nested_pair_batches.py) · [Потери](experiments/logic/nested_pair_access.py) |
| Неизвестная глубина, порядок, память | [Окно](docs/logic/NESTED_DEPTH_NOISE.md) · [Память](docs/logic/NESTED_DEPTH_MEMORY.md) · [32 блока](docs/logic/NESTED_DEPTH_BLOCKS.md) | [Состояния](experiments/logic/nested_depth_blocks.py) · [Режимы](experiments/logic/nested_lab.py) · [Интерфейс](web/tape-depth.js) |
| Два блока и ограничение памяти | [Чётные H](docs/logic/NESTED_DEPTH_TWO.md) · [Нечётные H при условии на ответ](docs/logic/NESTED_DEPTH_TOTAL.md) | [Неразличимые входы](experiments/logic/nested_depth_two.py) · [Поиск планов для нескольких блоков](experiments/logic/nested_depth_stages.py) |
| Частицы M, фазы, сборка, арифметика | [Сборка](docs/matter/FORMATION.md) · [Счётчик](docs/matter/M_COUNTER.md) | [matter](experiments/matter/) |
| Измерение длины, ошибки, цена, остановка | [Потери и возврат](docs/signals/READ_STRIP.md) · [Тишина](docs/signals/READ_FAMILY.md) · [Обратная связь](docs/signals/LIVE_READ.md) | [signals](experiments/signals/) |
| Программы, стирание, логические функции | [Команды](docs/machines/CLEAN_MACHINE.md) · [Формулы](docs/machines/BOOLEAN_PROGRAM.md) · [Кольца](docs/machines/RINGS.md) | [machines](experiments/machines/) |

## Как продолжать исследование

- До нового опыта проверьте, встречался ли вопрос под другими условиями.
  Сохраните новый вопрос в журнале с незанятым номером R и `[ ]`.
  При частичном результате укажите, что осталось, и сохраните `[ ]`.
  Для завершённой проверки ставьте `[x]`, включая опровержения.
- Запишите исходное правило, входы, границы, доступные измерения, единицу времени,
  критерий остановки и цену. Для перебора укажите охват и способ исключения случаев.
  Для общей теоремы покажите переход к произвольной длине. Для контрпримера сохраните вход.
- Свяжите результат в журнале со статьёй, воспроизводимой командой и тестом или данными.
  Добавляйте статью в [каталог](docs/README.md). Прикладную пользу за пределами модели
  оценивайте отдельно по соответствующему контролю из плана применений.

## Три способа считать мир 31128803-31128803

На открытой ленте за конечным стартом идут нули. [Таблица пар](docs/machines/CLEAN_MACHINE.md)
задана в [m_link.RULE](experiments/matter/m_link.py). Группа M проходит шесть фаз.
В опытах с длиной `A = 2121` — одна M на диагональном срезе.

- [inverter.frames](experiments/matter/inverter.py) обновляет исходные соседние пары.
  При полутакте `h` левый край пары имеет чётность `h mod 2`. Это независимая сверка
  для ускоренных расчётов. Проверяйте и время, и место ответа.
- `inverter.sweep` проводит один вход по диагонали с выходом в пустоту.
  Координаты пары `u = (h+x)/2` и `v = (h−x)/2`. Один шаг `u` и один полутакт `h`
  измеряют разные процессы. [formation](experiments/matter/formation.py) переводит
  горизонтальный старт в срез и разбирает свободный остаток.
- [m_counter.block](experiments/matter/m_counter.py) получает участок фиксированной ширины
  и историю на входе. Возвращает участок и историю на выходе для следующего блока.
  При склейке учитывайте пустые края, фазу и длительность истории.

В [кольцах](docs/machines/RINGS.md) вращается входной узор. Вычисляющая лента открыта.
Ширина программы измеряется в состояниях между чтениями. Длина ленты, число единиц
и повторные чтения учитываются отдельно.

## Запуск и проверка

Запускайте команды из корня на Python 3.10+. Примеры независимы.

```powershell
python lab.py
python -m experiments.models.worlds show 033-130 111 --ticks 4
python -m unittest tests.test_layout
python -m unittest tests.test_read_family tests.test_live_graph
python -m unittest tests.test_rings tests.test_nine_ring
python -m unittest tests.test_nested_lab tests.test_nested_depth_blocks tests.test_nested_pair_access
python -m unittest discover
```

- [lab.py](lab.py) обслуживает API и статические пути из `FILES`.
  Интерфейс в [web](web/), вход через [index.html](web/index.html) и [app.js](web/app.js).
  Адрес по умолчанию [127.0.0.1:8765](http://127.0.0.1:8765/). Порт задаёт `ATOMATHIC_PORT`.
- [test_layout](tests/test_layout.py) проверяет ресурсы, местные ссылки, якоря Markdown
  и пути в примерах. Для отдельных проверок нужны Node.js, GCC или G++ с C++17.
  Длительные переборы в [native](native/) воспроизводятся отдельно по статьям.
- Общие пути заданы в [experiments/paths.py](experiments/paths.py).
  [Результаты серий](data/trials/) и [сертификаты](data/certificates/) нужны для воспроизведения.
  Поиск весов в `read_fit` и `strip_fit` требует NumPy и SciPy, проверка готовых весов
  работает на целых числах. Временные сборки размещайте в `build/`.
  В `.lab/` находятся локальные сохранения пользователя и черновые запуски.
