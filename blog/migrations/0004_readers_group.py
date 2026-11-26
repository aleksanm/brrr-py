from django.contrib.auth.management import create_permissions
from django.db import migrations


def create_readers_group(apps, schema_editor):
    # permissions are made by post_migrate, after every migration: on a fresh database view_post doesn't exist yet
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
    readers, _ = Group.objects.get_or_create(name="Readers")
    readers.permissions.add(
        Permission.objects.get(content_type__app_label="blog", codename="view_post")
    )


class Migration(migrations.Migration):
    dependencies = [
        ("blog", "0003_post_embedding_post_search_vector_and_more"),
        ("auth", "0012_alter_user_first_name_max_length"),
        ("contenttypes", "0002_remove_content_type_name"),
    ]

    # reversing keeps the group: deleting it would drop the memberships staff set up
    operations = [
        migrations.RunPython(create_readers_group, migrations.RunPython.noop),
    ]
