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
2. В https://console.cloud.google.com/auth/clients настройте Google Auth Platform для личного использования. Для внешнего приложения в режиме Testing добавьте свой аккаунт в Test users. Создайте OAuth Client типа Web application. Сохраните Client ID и Client secret. Разрешения нужны только для идентификации и адреса электронной почты.
3. Загрузите содержимое архива в корень приватного Git-репозитория без секретов. На https://dashboard.render.com выберите New → Blueprint и подключите репозиторий. Введите OWNER_EMAIL (основной адрес Google), GOOGLE_CLIENT_ID, и GOOGLE_CLIENT_SECRET в настройках сервиса. Бесплатный план может уходить в спящий режим. Адрес сервиса берётся из RENDER_EXTERNAL_URL автоматически.
4. Скопируйте фактический HTTPS-адрес Render. В Google OAuth Client добавьте в Authorized redirect URIs адрес сервиса с окончанием /auth/callback, например https://flights-example.onrender.com/auth/callback. Сохраните изменения.
5. В веб-версии ChatGPT в настройках приложений включите режим разработчика, если он доступен. Создайте приложение с адресом сервиса, заканчивающимся на /mcp, и авторизацией OAuth с динамической регистрацией. Данные Google Client остаются на Render. Если ChatGPT показывает другой адрес возврата, проверьте его и добавьте точный адрес ChatGPT в allowed_client_redirect_uris в remote.py перед повторным развёртыванием.
6. Подключите приложение под указанной учётной записью Google. Проверьте поиск на будущую дату. После пересоздания экземпляра Render может потребоваться повторное подключение из-за временного хранилища OAuth. Используйте один экземпляр.

Другой хостинг должен завершать TLS и передавать PUBLIC_URL с внешним HTTPS-адресом без пути. Установите requirements-remote.txt, запустите python remote.py. Для всех тестов используйте python -m unittest. Не включайте логирование сетевых запросов с ключами.
