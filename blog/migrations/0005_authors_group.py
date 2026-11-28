from django.contrib.auth.management import create_permissions
from django.db import migrations


def create_authors_group(apps, schema_editor):
    # permissions are made by post_migrate, after every migration: on a fresh database add_post doesn't exist yet
    blog = apps.get_app_config("blog")
    # migration app configs have no models_module, and create_permissions skips such apps
    models_module = getattr(blog, "models_module", None)
    blog.models_module = True
    try:
        create_permissions(
            blog, apps=apps, verbosity=0, using=schema_editor.connection.alias
        )
    finally:
        blog.models_module = models_module

    Group = apps.get_model("auth", "Group")
    Permission = apps.get_model("auth", "Permission")
    authors, _ = Group.objects.get_or_create(name="Authors")
    # add, not set: permissions staff gave the group survive a re-run
    authors.permissions.add(
        Permission.objects.get(content_type__app_label="blog", codename="add_post"),
        Permission.objects.get(content_type__app_label="blog", codename="view_post"),
    )


class Migration(migrations.Migration):
    dependencies = [
        ("blog", "0004_readers_group"),
        ("auth", "0012_alter_user_first_name_max_length"),
        ("contenttypes", "0002_remove_content_type_name"),
    ]

    # reversing keeps the group: deleting it would drop the memberships staff set up
    operations = [
        migrations.RunPython(create_authors_group, migrations.RunPython.noop),
    ]
