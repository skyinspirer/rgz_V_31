# Вариант 31. Заказ мебели

| Код | Состояние | Описание |
|---|---|---|
| draft | Черновик | Клиент задаёт параметры заказа. |
| preparing | Подготовка | Дизайнер готовит эскиз и цену, замерщик вносит размеры. |
| awaiting_approval | Согласование | Заказ содержит оба результата и ожидает решения. |
| approved | Согласован | Производство может начать работу. |
| in_production | Изготовление | Производство изготавливает мебель. |
| completed | Завершён | Изготовление мебели завершено. |
| rejected | Отклонён | Клиент отказался от проекта. |
| expired | Срок истёк | Система закрыла заказ без ответа. |
| cancelled | Отменён | Клиент отменил заказ до начала изготовления. |

Каждый результат подготовки вносится один раз за цикл. При возврате в черновик размеры, эскиз и цена очищаются. Таймер имитирует роль system.

| Текущее состояние | Действие | Роль | Условие | Новое состояние |
|---|---|---|---|---|
| draft | submit | client | материал и бюджет заданы | preparing |
| preparing | design | designer | эскиз и цена заданы, замера нет | preparing |
| preparing | measure | measurer | размеры заданы, эскиза нет | preparing |
| preparing | design | designer | эскиз и цена заданы, замер есть | awaiting_approval |
| preparing | measure | measurer | размеры заданы, эскиз есть | awaiting_approval |
| awaiting_approval | approve | client | цена ≤ бюджет | approved |
| awaiting_approval | return_over_budget | system | цена > бюджет | draft |
| awaiting_approval | revise | client | нужна доработка | draft |
| awaiting_approval | reject | client | отказ клиента | rejected |
| awaiting_approval | expire | system | событие таймера, 7 дней | expired |
| approved | start | production | начало работы | in_production |
| in_production | finish | production | мебель изготовлена | completed |
| draft | cancel | client | отмена клиентом | cancelled |
| preparing | cancel | client | отмена клиентом | cancelled |
| approved | cancel | client | отмена клиентом | cancelled |
