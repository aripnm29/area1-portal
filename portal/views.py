import csv
import io
import mimetypes
import uuid
from datetime import date
from decimal import Decimal, InvalidOperation

from django.contrib import messages
from django.contrib.auth import login
from django.contrib.auth.decorators import login_required
from django.contrib.auth.forms import AuthenticationForm
from django.core.paginator import Paginator
from django.db import IntegrityError, transaction
from django.http import FileResponse, Http404
from django.shortcuts import get_object_or_404, redirect, render
from django.utils import timezone
from django.utils.dateparse import parse_date
from django.utils.http import url_has_allowed_host_and_scheme

from .forms import (AreaProfileForm, EmployeeBirthdayForm, EventForm, GalleryAlbumForm,
                    GalleryMediaForm, ImportUploadForm, NewsItemForm, PerformanceIndicatorForm)
from .models import (AreaProfile, AuditLog, EmployeeBirthday, Event, GalleryAlbum,
                     GalleryMedia, ImportBatch, NewsItem, PerformanceIndicator, PerformanceRecord,
                     PublicationStatus)
from .roles import can_manage


def public_records():
    return PerformanceRecord.objects.filter(public_approved=True, indicator__public_approved=True, indicator__active=True).select_related("indicator")


def home(request):
    now = timezone.localtime()
    news = NewsItem.objects.filter(status__in=(PublicationStatus.PUBLISHED, PublicationStatus.SCHEDULED), publish_at__lte=now).order_by("-featured", "-publish_at")[:4]
    birthday_qs = EmployeeBirthday.objects.filter(active=True, publication_approved=True, birthday_month=now.month).only("display_name", "birthday_month", "birthday_day", "region", "photo")
    birthdays = sorted(birthday_qs, key=lambda person: (person.birthday_day < now.day, person.birthday_day))[:5]
    events = Event.objects.filter(status=PublicationStatus.PUBLISHED, starts_at__gte=now).order_by("starts_at")[:3]
    albums = GalleryAlbum.objects.filter(status=PublicationStatus.PUBLISHED).prefetch_related("media")[:3]
    records = public_records().order_by("-period")[:4]
    context = {"news": news, "birthdays": birthdays, "events": events, "albums": albums, "records": records, "today": now}
    return render(request, "portal/home.html", context)


def performance(request):
    records = public_records()
    period = request.GET.get("period", "")
    region = request.GET.get("region", "")
    indicator_code = request.GET.get("indicator", "")
    if period:
        parsed = parse_date(f"{period}-01")
        if parsed:
            records = records.filter(period=parsed)
    if region:
        records = records.filter(region=region)
    if indicator_code:
        records = records.filter(indicator__code=indicator_code)
    region_options = public_records().exclude(region="").values_list("region", flat=True).distinct().order_by("region")
    latest = records.order_by("-updated_at").values_list("updated_at", flat=True).first()
    visible_records = list(records[:100])
    chart_data = {"labels": [], "datasets": []}
    if indicator_code:
        periods = sorted({record.period for record in visible_records})
        labels = [value.strftime("%b %Y") for value in periods]
        regions = sorted({record.region for record in visible_records})
        colors = ["#20b8c5", "#1769aa", "#f28c28", "#547a9f", "#7a5ca8", "#16846c", "#c24e5d", "#7a8b35"]
        datasets = []
        for index, current_region in enumerate(regions[:8]):
            by_period = {record.period: record.achievement for record in visible_records if record.region == current_region}
            datasets.append({"label": current_region or "Area 1", "data": [float(by_period[value]) if by_period.get(value) is not None else None for value in periods], "borderColor": colors[index], "backgroundColor": colors[index], "tension": 0.25, "spanGaps": False})
        chart_data = {"labels": labels, "datasets": datasets}
    indicator_options = PerformanceIndicator.objects.filter(active=True, public_approved=True, records__public_approved=True).distinct().order_by("code")
    context = {"records": visible_records, "period": period, "region": region, "regions": region_options, "indicator": indicator_code, "indicators": indicator_options, "last_updated": latest, "chart_data": chart_data}
    return render(request, "portal/performance.html", context)


def news_list(request):
    items = NewsItem.objects.filter(status__in=(PublicationStatus.PUBLISHED, PublicationStatus.SCHEDULED), publish_at__lte=timezone.now()).order_by("-featured", "-publish_at")
    query = request.GET.get("q", "").strip()
    category = request.GET.get("category", "")
    if query:
        from django.db.models import Q
        items = items.filter(Q(title__icontains=query) | Q(summary__icontains=query) | Q(body__icontains=query))
    if category:
        items = items.filter(category=category)
    page = Paginator(items, 10).get_page(request.GET.get("page"))
    return render(request, "portal/news_list.html", {"page": page, "query": query, "category": category, "categories": NewsItem.Category.choices})


def news_detail(request, slug):
    item = get_object_or_404(NewsItem, slug=slug)
    if not item.is_public:
        raise Http404
    return render(request, "portal/news_detail.html", {"item": item})


def birthdays(request):
    today = timezone.localdate()
    people = EmployeeBirthday.objects.filter(active=True, publication_approved=True, birthday_month=today.month).only("display_name", "birthday_month", "birthday_day", "region", "photo").order_by("birthday_day")
    return render(request, "portal/birthdays.html", {"people": people, "today": today})


def employee_photo_response(employee):
    if not employee.photo:
        raise Http404
    content_type = mimetypes.guess_type(employee.photo.name)[0] or "application/octet-stream"
    response = FileResponse(employee.photo.open("rb"), content_type=content_type)
    response["Cache-Control"] = "private, no-store"
    response["X-Content-Type-Options"] = "nosniff"
    return response


def employee_photo(request, employee_id):
    employee = get_object_or_404(EmployeeBirthday, pk=employee_id, active=True, publication_approved=True)
    return employee_photo_response(employee)


def event_list(request):
    events = Event.objects.filter(status=PublicationStatus.PUBLISHED).order_by("starts_at")
    return render(request, "portal/events.html", {"events": events})


def event_detail(request, slug):
    event = get_object_or_404(Event, slug=slug, status=PublicationStatus.PUBLISHED)
    return render(request, "portal/event_detail.html", {"event": event})


def gallery(request):
    albums = GalleryAlbum.objects.filter(status=PublicationStatus.PUBLISHED).prefetch_related("media")
    return render(request, "portal/gallery.html", {"albums": albums})


def gallery_detail(request, slug):
    album = get_object_or_404(GalleryAlbum, slug=slug, status=PublicationStatus.PUBLISHED)
    media = album.media.filter(published=True)
    return render(request, "portal/gallery_detail.html", {"album": album, "media": media})


def about(request):
    profile = AreaProfile.objects.order_by("pk").first()
    return render(request, "portal/about.html", {"profile": profile})


def tv_mode(request):
    now = timezone.localtime()
    records = public_records().order_by("indicator__code", "-period")[:12]
    news = NewsItem.objects.filter(status__in=(PublicationStatus.PUBLISHED, PublicationStatus.SCHEDULED), publish_at__lte=now).order_by("-featured", "-publish_at")[:4]
    events = Event.objects.filter(status=PublicationStatus.PUBLISHED, starts_at__gte=now).order_by("starts_at")[:4]
    return render(request, "portal/tv_mode.html", {"records": records, "news": news, "events": events})


def admin_login(request):
    if request.user.is_authenticated and request.user.is_staff:
        return redirect("admin_dashboard")
    form = AuthenticationForm(request, data=request.POST or None)
    form.fields["username"].widget.attrs.update({"autocomplete": "username", "autocapitalize": "none", "spellcheck": "false"})
    form.fields["password"].widget.attrs.update({"autocomplete": "current-password"})
    if request.method == "POST" and form.is_valid():
        user = form.get_user()
        if not user.is_staff:
            form.add_error(None, "Akun ini tidak memiliki akses administrator.")
        else:
            login(request, user)
            next_url = request.POST.get("next", "")
            if url_has_allowed_host_and_scheme(next_url, allowed_hosts={request.get_host()}, require_https=request.is_secure()):
                return redirect(next_url)
            return redirect("admin_dashboard")
    return render(request, "portal/admin_login.html", {"form": form})


def admin_required(module=None):
    def decorator(view_func):
        @login_required
        def wrapped(request, *args, **kwargs):
            if not request.user.is_staff or (module and not can_manage(request.user, module)):
                return render(request, "portal/access_denied.html", status=403)
            return view_func(request, *args, **kwargs)
        return wrapped
    return decorator


@admin_required("birthday")
def admin_employee_photo(request, employee_id):
    employee = get_object_or_404(EmployeeBirthday, pk=employee_id)
    return employee_photo_response(employee)


@admin_required()
def admin_dashboard(request):
    modules = [(key, label) for key, label in [("performance", "Performance"), ("news", "Berita & pengumuman"), ("birthday", "Data Karyawan & Ulang Tahun"), ("events", "Agenda"), ("gallery", "Galeri"), ("about", "Profil Area 1")] if can_manage(request.user, key)]
    is_super = request.user.is_superuser or request.user.groups.filter(name="Super Admin").exists()
    is_performance_admin = can_manage(request.user, "performance")
    return render(request, "portal/admin_dashboard.html", {
        "modules": modules,
        "recent_audit": AuditLog.objects.select_related("actor")[:8] if is_super else [],
        "imports": ImportBatch.objects.select_related("imported_by")[:5] if is_performance_admin else [],
        "is_performance_admin": is_performance_admin,
        "is_super_admin": is_super,
    })


MODULES = {
    "news": {"model": NewsItem, "form": NewsItemForm, "label": "Berita", "list": ("title", "category", "status", "publish_at")},
    "performance": {"model": PerformanceIndicator, "form": PerformanceIndicatorForm, "label": "Indikator KPI", "list": ("code", "name", "unit", "public_approved")},
    "birthday": {"model": EmployeeBirthday, "form": EmployeeBirthdayForm, "label": "Data Karyawan & Ulang Tahun", "list": ("display_name", "employee_number", "position", "region", "publication_approved")},
    "events": {"model": Event, "form": EventForm, "label": "Agenda", "list": ("title", "starts_at", "location", "status")},
    "gallery": {"model": GalleryAlbum, "form": GalleryAlbumForm, "label": "Album galeri", "list": ("title", "happened_on", "category", "status")},
    "gallery-media": {"model": GalleryMedia, "form": GalleryMediaForm, "label": "Media galeri", "list": ("title", "album", "published")},
    "about": {"model": AreaProfile, "form": AreaProfileForm, "label": "Profil Area 1", "list": ("title", "updated_at")},
}


def module_config(module):
    config = MODULES.get(module)
    if not config:
        raise Http404
    permission_module = "gallery" if module == "gallery-media" else module
    if module == "about":
        permission_module = "about"
    return config, permission_module


@admin_required()
def admin_module(request, module):
    config, permission_module = module_config(module)
    if not can_manage(request.user, permission_module):
        return render(request, "portal/access_denied.html", status=403)
    model = config["model"]
    objects = model.objects.all()
    if model is NewsItem:
        objects = objects.select_related("author")
    rows = []
    for obj in objects[:100]:
        if hasattr(obj, "get_status_display"):
            status = obj.get_status_display()
        elif hasattr(obj, "publication_approved"):
            status = "Persetujuan publikasi tercatat" if obj.publication_approved else "Belum ada persetujuan publikasi"
        elif hasattr(obj, "public_approved"):
            status = "Disetujui untuk publik" if obj.public_approved else "Belum disetujui untuk publik"
        elif hasattr(obj, "published"):
            status = "Tayang" if obj.published else "Draft"
        else:
            status = "Konten profil"
        rows.append({"object": obj, "status": status})
    return render(request, "portal/admin_module.html", {
        "module": module,
        "config": config,
        "rows": rows,
        "no_gallery_albums": module == "gallery-media" and not GalleryAlbum.objects.exists(),
    })


@admin_required()
def admin_edit(request, module, object_id=None):
    config, permission_module = module_config(module)
    if not can_manage(request.user, permission_module):
        return render(request, "portal/access_denied.html", status=403)
    model, form_class = config["model"], config["form"]
    instance = get_object_or_404(model, pk=object_id) if object_id else None
    if module == "about" and not instance:
        instance = model.objects.order_by("pk").first()
    if request.method == "POST":
        form = form_class(request.POST, request.FILES, instance=instance)
        if form.is_valid():
            obj = form.save(commit=False)
            if isinstance(obj, NewsItem):
                obj.author = obj.author if obj.pk else request.user
            if isinstance(obj, Event) and not obj.pk:
                obj.created_by = request.user
            obj.save()
            form.save_m2m()
            AuditLog.objects.create(actor=request.user, action="update" if instance else "create", object_type=model.__name__, object_id=str(obj.pk), object_label=str(obj), details={"changed_fields": form.changed_data})
            messages.success(request, f"{config['label']} berhasil disimpan.")
            return redirect("admin_module", module=module)
    else:
        form = form_class(instance=instance)
    return render(request, "portal/admin_form.html", {
        "form": form,
        "config": config,
        "module": module,
        "instance": instance,
        "no_gallery_albums": module == "gallery-media" and not GalleryAlbum.objects.exists(),
    })


@admin_required("performance")
def import_performance(request):
    if request.method == "POST" and "confirm" in request.POST:
        key = request.session.get("performance_import_key")
        preview = request.session.get(key) if key else None
        if not preview:
            messages.error(request, "Pratinjau import sudah kedaluwarsa. Unggah ulang file.")
            return redirect("admin_import")
        if preview["errors"]:
            messages.error(request, "Import dibatalkan karena masih ada baris yang tidak valid.")
            return redirect("admin_import")
        try:
            with transaction.atomic():
                batch = ImportBatch.objects.create(file_name=preview["file_name"], imported_by=request.user, valid_rows=len(preview["rows"]))
                for row in preview["rows"]:
                    PerformanceRecord.objects.create(
                        indicator_id=row["indicator_id"], period=date.fromisoformat(row["period"]), region=row["region"],
                        target=Decimal(row["target"]), actual=Decimal(row["actual"]), public_approved=row["public_approved"], created_by=request.user,
                    )
                AuditLog.objects.create(actor=request.user, action="import", object_type="ImportBatch", object_id=str(batch.pk), object_label=batch.file_name, details={"valid_rows": batch.valid_rows})
        except (IntegrityError, ValueError):
            messages.error(request, "Import gagal. Tidak ada baris yang disimpan; periksa kemungkinan duplikasi.")
        else:
            messages.success(request, f"{batch.valid_rows} baris berhasil diimpor.")
        request.session.pop(key, None)
        request.session.pop("performance_import_key", None)
        return redirect("admin_import")

    form = ImportUploadForm(request.POST or None, request.FILES or None)
    preview = None
    if request.method == "POST" and form.is_valid():
        upload = form.cleaned_data["file"]
        try:
            text = upload.read().decode("utf-8-sig")
            reader = csv.DictReader(io.StringIO(text))
        except (UnicodeDecodeError, csv.Error):
            form.add_error("file", "File tidak dapat dibaca. Simpan CSV dengan encoding UTF-8.")
        else:
            required = {"code", "period", "region", "target", "actual"}
            headers = set(reader.fieldnames or [])
            rows, errors, seen = [], [], set()
            if not required.issubset(headers):
                errors.append({"line": 1, "message": "Kolom wajib: code, period, region, target, actual."})
            else:
                indicators = {item.code: item for item in PerformanceIndicator.objects.filter(active=True)}
                for line, raw in enumerate(reader, start=2):
                    if line > 5001:
                        errors.append({"line": line, "message": "Batas import adalah 5.000 baris."})
                        break
                    try:
                        code = raw["code"].strip()
                        indicator = indicators.get(code)
                        if not indicator:
                            raise ValueError("Kode indikator tidak ditemukan atau tidak aktif.")
                        period = date.fromisoformat(raw["period"].strip() + "-01")
                        region_value = raw["region"].strip()
                        target, actual = Decimal(raw["target"]), Decimal(raw["actual"])
                        if not target.is_finite() or not actual.is_finite():
                            raise ValueError("Target dan realisasi harus berupa angka terbatas.")
                        duplicate_key = (code, period.isoformat(), region_value)
                        if duplicate_key in seen or PerformanceRecord.objects.filter(indicator=indicator, period=period, region=region_value).exists():
                            raise ValueError("Data KPI untuk periode dan regional tersebut sudah ada.")
                        seen.add(duplicate_key)
                        public_approved = raw.get("public_approved", "false").strip().lower() in {"1", "true", "yes", "ya"}
                        rows.append({"indicator_id": indicator.pk, "code": indicator.code, "period": period.isoformat(), "region": region_value, "target": str(target), "actual": str(actual), "public_approved": public_approved and indicator.public_approved})
                    except (KeyError, ValueError, InvalidOperation):
                        errors.append({"line": line, "message": "Periksa kode KPI, periode YYYY-MM, angka target/realisasi, dan duplikasi."})
            preview = {"file_name": upload.name[:255], "rows": rows, "errors": errors}
            if rows or errors:
                key = f"performance_import_{uuid.uuid4().hex}"
                request.session[key] = preview
                request.session["performance_import_key"] = key
    elif request.method == "POST" and "confirm" not in request.POST:
        pass
    current_key = request.session.get("performance_import_key")
    if not preview and current_key:
        preview = request.session.get(current_key)
    return render(request, "portal/admin_import.html", {"form": form, "preview": preview, "batches": ImportBatch.objects.select_related("imported_by")[:10]})


@admin_required()
def admin_audit(request):
    if not request.user.is_superuser and not request.user.groups.filter(name="Super Admin").exists():
        return render(request, "portal/access_denied.html", status=403)
    page = Paginator(AuditLog.objects.select_related("actor"), 30).get_page(request.GET.get("page"))
    return render(request, "portal/admin_audit.html", {"page": page})
