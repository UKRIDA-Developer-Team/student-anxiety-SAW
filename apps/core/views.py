from django.shortcuts import render


def home(request):
    """Landing page. Presentation only — no business logic here."""
    return render(request, "core/home.html")
