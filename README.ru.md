# Antigravity App 2.42.0 для Android

> **Статус:** активная разработка. Это ещё не полноценный релиз и не подтверждённый полный порт Antigravity App 2.42.0. Актуальная матрица возможностей: [`docs/FEATURE_MATRIX.md`](docs/FEATURE_MATRIX.md).

## Цель

Запустить официальные backend и UI Antigravity App 2.42.0 на Android ARM64, заменив интеграции Electron/desktop нативными Android-компонентами. **Сборка APK, подпись, тесты и публикация выполняются только в GitHub Actions.**

Сохраняются штатные проверки Google-аккаунта, лицензий, enterprise-политик и правил проверки плагинов. Сборок с обходом региональных или авторизационных проверок нет.

## Upstream

- Antigravity App **2.42.0**, build `6194469217894400`.
- Официальный Linux ARM64 `Antigravity.tar.gz`.
- SHA-256 архива: `0c1208bbbdaec55b5df080f0964d0ad9175d13e3d70def82fe4858d549d89175`.
- Подробности и хэши компонентов: [`docs/UPSTREAM.md`](docs/UPSTREAM.md).

## GitHub Actions

- `test.yml`: host-safe тесты для веток и pull request.
- `build.yml`: проверка upstream, защита от сборки старого core под версией 2.42.0, стандартная сборка и подпись приватным ключом, публикация APK/SHA-256/provenance.

Для release-сборки необходимы секреты `AGY_RELEASE_KEYSTORE_BASE64`, `AGY_RELEASE_KEY_ALIAS`, `AGY_RELEASE_KEY_PASS` и `AGY_RELEASE_STORE_PASS`. Встроенный debug keystore удалён и не используется как fallback.

Основная документация находится в [`README.md`](README.md). Исходный Android host импортирован из `werdio325-png/antigravity-android`.
