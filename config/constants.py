"""Constants and stop-words for the LeadGen system."""

# Stop-words for filtering out recruitment agencies
STOPWORDS_AGENCIES = [
    'кадровое агентство',
    'кадровый центр',
    'hr агентство',
    'hr-агентство',
    'рекрутинговое агентство',
    'рекрутинг',
    'подбор персонала',
    'headhunter',
    'superjob',
    'работа.ру',
    'zarplata.ru',
    'hh.ru',
    'job',
    'staff',
    'staffing',
    'кадры',
    'персонал',
    'аутсорсинг персонала',
    'аутстаффинг',
    'лизинг персонала',
]

# Company statuses to exclude
EXCLUDED_STATUSES = [
    'LIQUIDATED',
    'LIQUIDATING',
    'BANKRUPT',
    'REORGANIZING',
]

# Excluded legal forms (OPF)
EXCLUDED_OPF = [
    'ИП',
]

# HH.ru area codes
HH_AREAS = {
    'moscow': 1,
    'spb': 2,
    'ekaterinburg': 3,
    'novosibirsk': 4,
    'kazan': 88,
    'nizhny_novgorod': 66,
    'samara': 78,
    'rostov': 76,
    'ufa': 99,
    'krasnoyarsk': 54,
}

# HH.ru professional roles for management positions
HH_PROFESSIONAL_ROLES = {
    'top_management': 26,
    'project_manager': 36,
    'sales_director': 70,
    'financial_director': 16,
    'hr_director': 17,
}

# Default filter values
DEFAULT_MIN_REVENUE = 5_000_000  # 5 million rubles
DEFAULT_MAX_REVENUE = 0  # 0 = no limit
DEFAULT_MIN_EMPLOYEES = 0
DEFAULT_MAX_EMPLOYEES = 0

# API rate limits
RATE_LIMITS = {
    'hh': 5,           # requests per minute
    'dadata': 10000,   # requests per month (free tier)
    'vektor': 1000,    # requests per day
    'yandex_maps': 1000,  # requests per day (free tier)
    'twogis': 1000,    # requests per day
}

# Lead statuses
class LeadStatus:
    NEW = 'new'
    IDENTIFIED = 'identified'
    ENRICHED = 'enriched'
    CONTACT_FOUND = 'contact_found'
    EXPORTED = 'exported'
    FAILED = 'failed'
    DUPLICATE = 'duplicate'

# Lead sources
class LeadSource:
    HH = 'hh.ru'
    AVITO = 'avito.ru'
    YANDEX_MAPS = 'yandex.maps'
    TWOGIS = '2gis'
