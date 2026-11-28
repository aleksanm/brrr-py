from django import forms

from .models import Post


class PostForm(forms.ModelForm):
    """The site's create form. Only these fields are read from a submission: the slug, author,
    status and publication date are set by `blog.services.create_post`."""

    class Meta:
        model = Post
        fields = ["title", "category", "body"]
