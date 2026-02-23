# Perle Labs

## EN

**Perle Labs** is an autonomous bot for interacting with the **Perle (perle.xyz)** platform, which appears to be a Solana-based quest and points farming system. The project automates account login/registration, completing quests, claiming badges, social interactions (Twitter/Discord), and includes configurable settings for multiple wallets, proxies, and AI-powered task answering.

## RU

**Perle Labs** — автономный бот для взаимодействия с платформой **Perle (perle.xyz)**, которая представляет собой систему квестов и фарминга очков на базе Solana. Проект автоматизирует регистрацию/вход в аккаунт, выполнение квестов, сбор бейджей, социальные взаимодействия (Twitter/Discord) и включает настраиваемые параметры для работы с несколькими кошельками, прокси, а также использование AI для ответов на задания.

---

## Functionality

* Account registration and login via Perle platform using Solana wallet signature
* Solana balance checking and automated bridging from EVM networks (if balance low)
* Fetch active projects and quests (tasks) from Perle platform
* AI-powered answering of multiple-choice and audio tasks using OpenAI/OpenRouter API
* Social task completion: Twitter follow, Discord join, and verification
* Automatic badge claiming for eligible badges with transaction signing
* Multi-wallet support with parallel execution
* Proxy support with automatic bad‑proxy replacement
* Twitter token support with automatic bad‑token replacement
* Discord token support with automatic bad‑token replacement
* Configurable delays, thread counts, wallet selection ranges
* Automated SOL withdrawal to specified addresses
* Full logging of all activities and errors
* Database storage for wallet states (SQLite)
* Private key encryption option for security
* GitHub update checking
* Reserve files system for backup tokens and proxies

## Функциональность

* Регистрация и вход в аккаунт на платформе Perle через подпись кошелька Solana
* Проверка баланса Solana и автоматический бридж из EVM-сетей (если баланс низкий)
* Получение активных проектов и квестов (заданий) с платформы Perle
* Ответы на задания с выбором вариантов и аудиозадачи с помощью AI (OpenAI/OpenRouter API)
* Выполнение социальных заданий: подписка в Twitter, вступление в Discord, верификация
* Автоматический сбор доступных бейджей с подписанием транзакций
* Поддержка нескольких кошельков с параллельным выполнением
* Поддержка прокси с автоматической заменой "плохих" прокси
* Поддержка Twitter-токенов с автоматической заменой "плохих" токенов
* Поддержка Discord-токенов с автоматической заменой "плохих" токенов
* Настраиваемые задержки, количество потоков, диапазон выбора кошельков
* Автоматический вывод SOL на указанные адреса
* Полное логирование всех действий и ошибок
* Хранение состояний кошельков в базе данных (SQLite)
* Опция шифрования приватных ключей для безопасности
* Проверка обновлений на GitHub
* Система резервных файлов для токенов и прокси

---

## Requirements

* Python version **3.10 – 3.12** (recommended: 3.11+)
* Solana wallet private keys
* Solana balance for transaction fees (or EVM private keys for auto-bridging)
* CapMonster API key 
* Proxies (optional; loaded from `proxy.txt`)
* Twitter tokens (optional; for Twitter tasks)
* Discord tokens (optional; for Discord tasks)
* OpenAI/OpenRouter API key (for AI task answering)

## Требования

* Python версия **3.10 – 3.12** (рекомендуется: 3.11+)
* Приватные ключи кошельков Solana
* Баланс Solana для оплаты комиссий (или приватные ключи EVM для автоматического бриджа)
* Ключ API CapMonster
* Прокси (опционально; загружаются из `proxy.txt`)
* Twitter-токены (опционально; для заданий в Twitter)
* Discord-токены (опционально; для заданий в Discord)
* Ключ API OpenAI/OpenRouter (для ответов на задания с помощью AI)

---

## Installation

1. Clone the repository:

   ```bash
   git clone git@github.com:Grind-boys/perle.git
   cd perle
   ```

2. Install dependencies:

   ```bash
   python install.py
   ```

3. Activate the virtual environment:

   **Windows**
   ```bash
   venv\Scripts\activate
   ```

   **Linux / macOS**
   ```bash
   source venv/bin/activate
   ```

4. Run the bot:

   ```bash
   python main.py
   ```

## Установка

1. Клонируйте репозиторий:

   ```bash
   git clone git@github.com:Grind-boys/perle.git
   cd perle
   ```

2. Установите зависимости:

   ```bash
   python install.py
   ```

3. Активируйте виртуальное окружение:

   **Windows**
   ```bash
   venv\Scripts\activate
   ```

   **Linux / macOS**
   ```bash
   source venv/bin/activate
   ```

4. Запустите бота:

   ```bash
   python main.py
   ```

---

## Project Structure

```
perle/
├── data/                     # Configuration constants, models, RPC settings
│   ├── config.py
│   ├── constants.py         # PROJECT_NAME, PROJECT_SHORT_NAME
│   ├── models.py
│   ├── rpc.py
│   └── settings.py          # Settings loader
├── files/                    # User configuration files (auto-created)
│   ├── logs/                # Log files
│   ├── private_keys.txt     # Solana private keys (one per line)
│   ├── proxy.txt            # Proxies (optional)
│   ├── twitter_tokens.txt   # Twitter bearer tokens (optional)
│   ├── discord_tokens.txt   # Discord tokens (optional)
│   ├── reserve_proxy.txt    # Backup proxies
│   ├── reserve_twitter.txt  # Backup Twitter tokens
│   ├── reserve_discord.txt  # Backup Discord tokens
│   ├── withdraw_addresses.txt  # Addresses for SOL withdrawal
│   ├── deposit_private_keys.txt # EVM private keys for bridging
│   ├── settings.yaml        # Main configuration (auto‑created)
│   └── answers.json         # Pre-defined answers for certain tasks
├── libs/                     # Core async Solana client and utilities
├── modules/                  # Platform‑specific modules
│   ├── perle.py             # Perle API client & authentication
│   ├── deposit.py           # EVM-to-Solana bridging module
│   └── ai.py                # AI service for task answering
├── functions/                # Business‑logic orchestration
│   ├── activity.py          # Wallet‑level activity scheduler
│   └── controller.py        # Core quest/badge controller
├── utils/                    # Utilities (DB, encryption, browser, etc.)
│   ├── create_files.py      # Creates required files and settings.yaml
│   ├── settings_template.yaml # Template for settings.yaml
│   └── ...
└── main.py                  # CLI entry point with interactive menu
```

## Структура проекта

```
perle/
├── data/                     # Константы конфигурации, модели, настройки RPC
│   ├── config.py
│   ├── constants.py         # PROJECT_NAME, PROJECT_SHORT_NAME
│   ├── models.py
│   ├── rpc.py
│   └── settings.py          # Загрузчик настроек
├── files/                    # Пользовательские конфигурационные файлы (создаются автоматически)
│   ├── logs/                # Лог-файлы
│   ├── private_keys.txt     # Приватные ключи Solana (по одному на строку)
│   ├── proxy.txt            # Прокси (опционально)
│   ├── twitter_tokens.txt   # Twitter токены (опционально)
│   ├── discord_tokens.txt   # Discord токены (опционально)
│   ├── reserve_proxy.txt    # Резервные прокси
│   ├── reserve_twitter.txt  # Резервные Twitter токены
│   ├── reserve_discord.txt  # Резервные Discord токены
│   ├── withdraw_addresses.txt  # Адреса для вывода SOL
│   ├── deposit_private_keys.txt # EVM приватные ключи для бриджа
│   ├── settings.yaml        # Основная конфигурация (создаётся автоматически)
│   └── answers.json         # Предопределённые ответы для некоторых заданий
├── libs/                     # Ядро асинхронного клиента Solana и утилиты
├── modules/                  # Платформо-специфичные модули
│   ├── perle.py             # Perle API клиент и аутентификация
│   ├── deposit.py           # Модуль бриджа из EVM в Solana
│   └── ai.py                # AI сервис для ответов на задания
├── functions/                # Оркестрация бизнес-логики
│   ├── activity.py          # Планировщик действий на уровне кошелька
│   └── controller.py        # Основной контроллер квестов/бейджей
├── utils/                    # Утилиты (БД, шифрование, браузер и т.д.)
│   ├── create_files.py      # Создаёт необходимые файлы и settings.yaml
│   ├── settings_template.yaml # Шаблон для settings.yaml
│   └── ...
└── main.py                  # Точка входа CLI с интерактивным меню
```

---

## Configuration

### 1. `files/` folder

Place the following text files in the `files/` directory (created automatically by `utils/create_files.py` on first run):

* `private_keys.txt`: one Solana private key per line (base58 format)
* `proxy.txt`: one proxy per line (formats: `http://user:pass@ip:port`)
* `twitter_tokens.txt`: one Twitter token per line (optional)
* `discord_tokens.txt`: one Discord token per line (optional)
* `reserve_proxy.txt`: backup proxies used when a proxy is marked "BAD"
* `reserve_twitter.txt`: backup Twitter tokens
* `reserve_discord.txt`: backup Discord tokens
* `withdraw_addresses.txt`: withdrawal addresses for SOL (one address per line matching wallet order; optional)
* `deposit_private_keys.txt`: EVM private keys for bridging from EVM networks to Solana (optional)

## Конфигурация

### 1. Папка `files/`

Поместите следующие текстовые файлы в директорию `files/` (создаётся автоматически при первом запуске через `utils/create_files.py`):

* `private_keys.txt`: один приватный ключ Solana на строку (формат base58)
* `proxy.txt`: один прокси на строку (форматы: `http://user:pass@ip:port`)
* `twitter_tokens.txt`: один Twitter-токен на строку (опционально)
* `discord_tokens.txt`: один Discord-токен на строку (опционально)
* `reserve_proxy.txt`: резервные прокси, используемые когда прокси помечен как "BAD"
* `reserve_twitter.txt`: резервные Twitter-токены
* `reserve_discord.txt`: резервные Discord-токены
* `withdraw_addresses.txt`: адреса для вывода SOL (один адрес на строку, соответствующий порядку кошельков; опционально)
* `deposit_private_keys.txt`: приватные ключи EVM для бриджа из EVM-сетей в Solana (опционально)

### 2. Main configuration — `settings.yaml`

The settings file is generated automatically from a template. Below are the key parameters:

```yaml
#Settings for the application

# Whether to encrypt private keys
private_key_encryption: true

#Number of retrys
retry: 3

# Number of threads to use for processing wallets
threads: 1

# BY DEFAULT: [0,0] - all wallets
# Example: [2, 6] will run wallets 2,3,4,5,6
# [4,4] will run only wallet 4
range_wallets_to_run: [0,0]

# Whether to shuffle the list of wallets before processing
shuffle_wallets: true

# Working only if range_wallet_to_run = [0,0]
# BY DEFAULT: [] - all wallets
# Example: [1, 3, 8] - will run only 1, 3 and 8 wallets
exact_wallets_to_run: []

# Show wallet address in logs
show_wallet_address_logs: false

#Check for github updates
check_git_updates: true

# The log level for the application. Options: DEBUG, INFO, WARNING, ERROR
log_level : INFO

# Delay before running the new cicle of wallets after it has completed all actions (12 - 24 hrs default)
random_pause_wallet_after_completion:
  min: 43200
  max: 86400

# Random pause between actions in seconds
random_pause_between_actions:
  min: 60
  max: 180

# Random pause between between projects executions in seconds. Default = 10-20 minutes
random_pause_between_projects:
  min: 600
  max: 1200

# Random pause to start wallet in seconds
random_pause_start_wallet:
  min: 0
  max: 60

#Random count complete project for cycle 0-0 = all
random_complete_project:
  min: 3
  max: 10

#Chance for wrong answer in %. 5 = 5%. We're not bots, right?
wrong_chance_answer: 5

# Referral codes. Example [VswZpb]
invite_codes: []

#Use only settings invite codes. If true, only invite codes from the setting above will be applied. If False, random ref codes from both invite_codes and database will be applied.
only_settings_invite_codes: false

#Api key from https://dash.capmonster.cloud/
capmonster_api_key:

#OPENAI API KEY from https://openrouter.ai/settings/routing
#Model for text tasks can check here: https://openrouter.ai/models?fmt=cards&output_modalities=text. GPT 5 have 99% success rate
#Model for text to speech can check here: https://openrouter.ai/models?fmt=cards&output_modalities=audio. GPT audio mini - cheapest
ai_settings:
  openai_api_key:
  model: gpt-5
  tts_model: openai/gpt-audio-mini

#Off/On relay bridge from evm to Solana
relay_bridge: True
#Network for bridge to solana. Available [ethereum, arbitrum, base, optimism, mode, bsc, soneium, lisk, unichain, arbitrum_nova, zksync]
network_for_bridge: ['base', 'arbitrum', 'optimism']
#Bridge in USD from ETH to Solana from random available network
deposit_amount:
  min: 1.5
  max: 2.0
#Claim badges. 1 badge = 0.4$ in SOL. Wallet will be claim 2-5 badges
claim_badges: True
```

### 2. Основная конфигурация — `settings.yaml`

Файл настроек генерируется автоматически из шаблона. Ниже приведены ключевые параметры:

```yaml
#Настройки для приложения

# Шифровать ли приватные ключи
private_key_encryption: true

#Количество повторных попыток
retry: 3

# Количество потоков для обработки кошельков
threads: 1

# ПО УМОЛЧАНИЮ: [0,0] - все кошельки
# Пример: [2, 6] запустит кошельки 2,3,4,5,6
# [4,4] запустит только кошелек 4
range_wallets_to_run: [0,0]

# Перемешивать ли список кошельков перед обработкой
shuffle_wallets: true

# Работает только если range_wallet_to_run = [0,0]
# ПО УМОЛЧАНИЮ: [] - все кошельки
# Пример: [1, 3, 8] - запустит только кошельки 1, 3 и 8
exact_wallets_to_run: []

# Показывать адрес кошелька в логах
show_wallet_address_logs: false

#Проверять обновления на GitHub
check_git_updates: true

# Уровень логирования для приложения. Варианты: DEBUG, INFO, WARNING, ERROR
log_level : INFO

# Задержка перед запуском нового цикла кошельков после завершения всех действий (по умолчанию 12-24 часа)
random_pause_wallet_after_completion:
  min: 43200
  max: 86400

# Случайная пауза между действиями в секундах
random_pause_between_actions:
  min: 60
  max: 180

# Случайная пауза между выполнением проектов в секундах. По умолчанию = 10-20 минут
random_pause_between_projects:
  min: 600
  max: 1200

# Случайная пауза перед запуском кошелька в секундах
random_pause_start_wallet:
  min: 0
  max: 60

#Случайное количество завершенных проектов за цикл 0-0 = все
random_complete_project:
  min: 3
  max: 10

#Вероятность неправильного ответа в %. 5 = 5%. Мы же не боты, правда?
wrong_chance_answer: 5

# Реферальные коды. Пример [VswZpb]
invite_codes: []

#Использовать только реф. коды из настроек. Если true, будут применяться только коды из настройки выше. Если False, случайные коды из обоих invite_codes и базы данных.
only_settings_invite_codes: false

#API ключ от https://dash.capmonster.cloud/
capmonster_api_key:

#OPENAI API KEY от https://openrouter.ai/settings/routing
#Модель для текстовых заданий можно посмотреть здесь: https://openrouter.ai/models?fmt=cards&output_modalities=text. GPT 5 имеет 99% успешных ответов
#Модель для преобразования текста в речь можно посмотреть здесь: https://openrouter.ai/models?fmt=cards&output_modalities=audio. GPT audio mini - самая дешевая
ai_settings:
  openai_api_key:
  model: gpt-5
  tts_model: openai/gpt-audio-mini

#Вкл/Выкл релейный бридж из evm в Solana
relay_bridge: True
#Сеть для бриджа в Solana. Доступны [ethereum, arbitrum, base, optimism, mode, bsc, soneium, lisk, unichain, arbitrum_nova, zksync]
network_for_bridge: ['base', 'arbitrum', 'optimism']
#Сумма бриджа в USD из ETH в Solana из случайной доступной сети
deposit_amount:
  min: 1.5
  max: 2.0
#Собирать бейджи. 1 бейдж = 0.4$ в SOL. Кошелек будет собирать 2-5 бейджей
claim_badges: True
```
