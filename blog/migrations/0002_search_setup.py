from django.contrib.postgres.operations import TrigramExtension, UnaccentExtension
from django.db import migrations
from pgvector.django import VectorExtension


class Migration(migrations.Migration):
    dependencies = [("blog", "0001_initial")]  # keep what was generated

    operations = [
        UnaccentExtension(),
        TrigramExtension(),
        VectorExtension(),  # no-op if already created as superuser
        migrations.RunSQL(
            sql="""
                CREATE TEXT SEARCH CONFIGURATION simple_unaccent (COPY = simple);
                ALTER TEXT SEARCH CONFIGURATION simple_unaccent
                    ALTER MAPPING FOR hword, hword_part, word WITH unaccent, simple;
            """,
            reverse_sql="DROP TEXT SEARCH CONFIGURATION IF EXISTS simple_unaccent;",
        ),
    ]
