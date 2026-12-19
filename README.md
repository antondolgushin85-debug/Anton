# Google Flights через Fast-Flights без API-ключа

Для ChatGPT см. раздел ниже. Локальный MCP-сервер для клиентов с поддержкой stdio. Проверен на Python 3.12.
В каталоге проекта выполните команды

```bash
python3 -m venv .venv
.venv/bin/python -m pip install -r requirements.txt
.venv/bin/python -m unittest test_server
```

В Windows используйте py вместо python3 и .venv\Scripts\python.exe вместо .venv/bin/python.

Пример конфигурации клиента. Замените оба пути на абсолютные пути после распаковки.

```json
{
  "mcpServers": {
    "flights": {
      "command": "/path/flights/.venv/bin/python",
      "args": ["/path/flights/server.py"]
    }
  }
}
```

Перезапустите клиент. Попросите найти прямые рейсы из IST в FCO на будущую дату в EUR.
Инструмент search_flights принимает origin, destination, departure (YYYY-MM-DD).
Дополнительно доступны return_date, currency (USD по умолчанию), adults (1–9), cabin (economy, premium, business, first), nonstop и limit (1–30). Для поездки туда-обратно показаны варианты вылета туда. Обратный рейс и итоговую цену проверьте по ссылке search_url. Время местное, длительность сегмента в минутах.

Параметры передаются Google. Библиотека неофициальная. При ограничении доступа или изменении сайта откройте search_url вручную. Бронирование недоступно.

## Подключение к ChatGPT через Render

1. Для локального запуска регистрация не нужна. Для внешнего сервера настройте авторизацию владельца по инструкции ниже.
2. В Render создайте сервис по render.yaml. Укажите числовой ID владельца GitHub в OWNER_GITHUB_ID. Без учётных данных OAuth поиск закрыт. Статус доступен по /healthz.
3. В https://github.com/settings/applications/new создайте OAuth App. Homepage URL — публичный адрес сервиса Render, Authorization callback URL — тот же адрес с /auth/callback. Авторизация запрашивает read:user для проверки ID.
4. В Render → Environment сохраните Client ID в GITHUB_CLIENT_ID и Client secret в GITHUB_CLIENT_SECRET. Не публикуйте секрет. Перезапустите сервис.
5. В ChatGPT в режиме разработчика подключите адрес сервиса с /mcp через OAuth с динамической регистрацией. Подтвердите вход в GitHub. После перезапуска бесплатного экземпляра может понадобиться повторное подключение.

## Проверка на Railway

Разверните ветку railway из Dockerfile с railway.toml и создайте публичный домен Railway. Для проверки задайте FLIGHTS_SMOKE=1 и найдите в журнале Flight self-test. До настройки OAuth /healthz доступен, а /mcp закрыт. Проверяйте число найденных рейсов отдельно от доступности сервера. После проверки выключите FLIGHTS_SMOKE.

Для входа задайте OWNER_GITHUB_ID, GITHUB_CLIENT_ID и GITHUB_CLIENT_SECRET в Railway. Сервис использует RAILWAY_PUBLIC_DOMAIN при отсутствии PUBLIC_URL и RENDER_EXTERNAL_URL. Добавьте в GitHub OAuth App адрес https://<домен Railway>/auth/callback, сохранив старый адрес на время перехода. Подключите https://<домен Railway>/mcp в ChatGPT и проверьте поиск под учётной записью владельца.
