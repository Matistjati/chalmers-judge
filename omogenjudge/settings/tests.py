import os

from omogenjudge.settings.base import *  # noqa

SECRET_KEY = 'not a very secret key'

# The migrations and some of the models need PostgreSQL.
DATABASES = {
    'default': {
        'ENGINE': 'django.db.backends.postgresql_psycopg2',
        'NAME': 'omogenjudge',
        'USER': 'omogenjudge',
        'PASSWORD': 'omogenjudge',
        'HOST': os.environ.get('TEST_DB_HOST', 'localhost'),
        'PORT': os.environ.get('TEST_DB_PORT', '5432'),
    }
}

# The Mailjet client refuses to be created without credentials.
MAILJET_API_KEY = 'test'
MAILJET_API_SECRET = 'test'
