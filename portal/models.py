from decimal import Decimal
from pathlib import Path
import uuid

from django.conf import settings
from django.core.validators import MaxValueValidator, MinValueValidator, URLValidator
from django.db import models
from django.utils import timezone
from django.utils.text import slugify


class PublicationStatus(models.TextChoices):
    DRAFT = "draft", "Draft"
    SCHEDULED = "scheduled", "Terjadwal"
    PUBLISHED = "published", "Terbit"
    ARCHIVED = "archived", "Arsip"


HTTPS_URL = URLValidator(schemes=["https"])


def employee_photo_path(instance, filename):
    extension = Path(filename).suffix.lower()
    return f"employee-photos/{uuid.uuid4().hex}{extension}"


def validate_employee_photo_size(file):
    if getattr(file, "_committed", False):
        return
    if file.size > 5 * 1024 * 1024:
        from django.core.exceptions import ValidationError
        raise ValidationError("Ukuran foto maksimal 5 MB.")


class NewsItem(models.Model):
    class Category(models.TextChoices):
        AREA = "area", "Area 1"
        ANNOUNCEMENT = "announcement", "Pengumuman"
        ACTIVITY = "activity", "Kegiatan"
    title = models.CharField("Judul", max_length=180)
    slug = models.SlugField(max_length=200, unique=True, blank=True)
    summary = models.CharField("Ringkasan", max_length=300)
    body = models.TextField("Isi berita")
    category = models.CharField("Kategori", max_length=20, choices=Category.choices, default=Category.AREA)
    image_url = models.URLField("URL gambar (opsional)", blank=True, validators=[HTTPS_URL])
    author = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT, related_name="portal_news")
    featured = models.BooleanField("Tampilkan sebagai berita unggulan", default=False)
    status = models.CharField(max_length=12, choices=PublicationStatus.choices, default=PublicationStatus.DRAFT)
    publish_at = models.DateTimeField("Jadwalkan publikasi", default=timezone.now)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ("-publish_at", "-pk")
        permissions = [("publish_newsitem", "Can publish news item")]

    def save(self, *args, **kwargs):
        if not self.slug:
            base = slugify(self.title)[:180] or "berita"
            candidate, suffix = base, 2
            while NewsItem.objects.exclude(pk=self.pk).filter(slug=candidate).exists():
                candidate, suffix = f"{base}-{suffix}", suffix + 1
            self.slug = candidate
        super().save(*args, **kwargs)

    @property
    def is_public(self):
        return self.status in {PublicationStatus.PUBLISHED, PublicationStatus.SCHEDULED} and self.publish_at <= timezone.now()

    def __str__(self):
        return self.title


class PerformanceIndicator(models.Model):
    class Direction(models.TextChoices):
        HIGHER = "higher", "Semakin tinggi semakin baik"
        LOWER = "lower", "Semakin rendah semakin baik"
        CUSTOM = "custom", "Rumus khusus (belum dihitung otomatis)"
    code = models.CharField("Kode KPI", max_length=32, unique=True)
    name = models.CharField("Nama indikator", max_length=180)
    definition = models.TextField("Definisi", blank=True)
    unit = models.CharField("Satuan", max_length=48, blank=True)
    owner = models.CharField("Pemilik data", max_length=120, blank=True)
    direction = models.CharField(max_length=12, choices=Direction.choices, default=Direction.HIGHER)
    public_approved = models.BooleanField("Disetujui untuk publik", default=False)
    warning_threshold = models.DecimalField(max_digits=7, decimal_places=2, default=80)
    target_threshold = models.DecimalField(max_digits=7, decimal_places=2, default=100)
    active = models.BooleanField(default=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ("code",)

    def __str__(self):
        return f"{self.code} — {self.name}"


class PerformanceRecord(models.Model):
    indicator = models.ForeignKey(PerformanceIndicator, on_delete=models.PROTECT, related_name="records")
    period = models.DateField("Periode laporan")
    region = models.CharField("Regional", max_length=100, blank=True)
    target = models.DecimalField(max_digits=16, decimal_places=3)
    actual = models.DecimalField(max_digits=16, decimal_places=3)
    public_approved = models.BooleanField("Data ini disetujui untuk publik", default=False)
    created_by = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ("-period", "indicator__code", "region")
        constraints = [models.UniqueConstraint(fields=("indicator", "period", "region"), name="uniq_kpi_period_region")]
        indexes = [models.Index(fields=("period", "region"))]

    @property
    def achievement(self):
        if self.indicator.direction == PerformanceIndicator.Direction.CUSTOM:
            return None
        if self.target == 0:
            return None
        if self.indicator.direction == PerformanceIndicator.Direction.LOWER:
            if self.actual == 0:
                return None
            value = self.target / self.actual * Decimal("100")
        else:
            value = self.actual / self.target * Decimal("100")
        return value.quantize(Decimal("0.1"))

    @property
    def status_label(self):
        value = self.achievement
        if value is None:
            return "Belum dihitung"
        if value >= self.indicator.target_threshold:
            return "Mencapai target"
        if value >= self.indicator.warning_threshold:
            return "Perlu perhatian"
        return "Di bawah target"

    def __str__(self):
        return f"{self.indicator.code} · {self.period:%Y-%m} · {self.region or 'Area 1'}"


class ImportBatch(models.Model):
    file_name = models.CharField(max_length=255)
    imported_by = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT)
    created_at = models.DateTimeField(auto_now_add=True)
    valid_rows = models.PositiveIntegerField(default=0)
    rejected_rows = models.PositiveIntegerField(default=0)
    status = models.CharField(max_length=20, default="completed")

    class Meta:
        ordering = ("-created_at",)

    def __str__(self):
        return f"{self.file_name} ({self.created_at:%Y-%m-%d %H:%M})"


class EmployeeBirthday(models.Model):
    MONTH_CHOICES = [(1, "Januari"), (2, "Februari"), (3, "Maret"), (4, "April"), (5, "Mei"), (6, "Juni"), (7, "Juli"), (8, "Agustus"), (9, "September"), (10, "Oktober"), (11, "November"), (12, "Desember")]
    display_name = models.CharField("Nama tampilan", max_length=100)
    employee_number = models.CharField("NIK / nomor karyawan", max_length=40, blank=True)
    position = models.CharField("Jabatan", max_length=120, blank=True)
    birthday_month = models.PositiveSmallIntegerField("Bulan ulang tahun", choices=MONTH_CHOICES)
    birthday_day = models.PositiveSmallIntegerField("Tanggal ulang tahun", validators=[MinValueValidator(1), MaxValueValidator(31)])
    region = models.CharField("Regional", max_length=100, blank=True)
    photo = models.ImageField("Foto karyawan", upload_to=employee_photo_path, blank=True, validators=[validate_employee_photo_size])
    active = models.BooleanField("Masih aktif", default=True)
    publication_approved = models.BooleanField("Persetujuan publikasi data/foto tercatat", default=False)
    consent_reference = models.CharField("Referensi persetujuan (opsional)", max_length=120, blank=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ("birthday_month", "birthday_day", "display_name")

    def clean(self):
        from datetime import date
        from django.core.exceptions import ValidationError
        if self.birthday_month and self.birthday_day:
            try:
                date(2000, self.birthday_month, self.birthday_day)
            except ValueError as error:
                raise ValidationError({"birthday_day": "Tanggal tersebut tidak sesuai dengan bulan yang dipilih."}) from error

    def __str__(self):
        return self.display_name


class Event(models.Model):
    class Status(models.TextChoices):
        DRAFT = "draft", "Draft"
        PUBLISHED = "published", "Terbit"
        CANCELLED = "cancelled", "Dibatalkan"
        ARCHIVED = "archived", "Arsip"
    title = models.CharField(max_length=180)
    slug = models.SlugField(max_length=200, unique=True, blank=True)
    description = models.TextField()
    starts_at = models.DateTimeField("Mulai")
    ends_at = models.DateTimeField("Selesai", null=True, blank=True)
    location = models.CharField(max_length=180, blank=True)
    category = models.CharField(max_length=100, blank=True)
    status = models.CharField(max_length=12, choices=Status.choices, default=Status.DRAFT)
    created_by = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ("starts_at",)

    def save(self, *args, **kwargs):
        if not self.slug:
            base = slugify(self.title)[:180] or "agenda"
            candidate, suffix = base, 2
            while Event.objects.exclude(pk=self.pk).filter(slug=candidate).exists():
                candidate, suffix = f"{base}-{suffix}", suffix + 1
            self.slug = candidate
        super().save(*args, **kwargs)

    @property
    def is_public(self):
        return self.status == PublicationStatus.PUBLISHED

    def __str__(self):
        return self.title


class GalleryAlbum(models.Model):
    title = models.CharField(max_length=180)
    slug = models.SlugField(max_length=200, unique=True, blank=True)
    description = models.TextField(blank=True)
    happened_on = models.DateField(null=True, blank=True)
    category = models.CharField(max_length=100, blank=True)
    cover_url = models.URLField(blank=True, validators=[HTTPS_URL])
    status = models.CharField(max_length=12, choices=PublicationStatus.choices, default=PublicationStatus.DRAFT)

    class Meta:
        ordering = ("-happened_on", "title")

    def save(self, *args, **kwargs):
        if not self.slug:
            base = slugify(self.title)[:180] or "album"
            candidate, suffix = base, 2
            while GalleryAlbum.objects.exclude(pk=self.pk).filter(slug=candidate).exists():
                candidate, suffix = f"{base}-{suffix}", suffix + 1
            self.slug = candidate
        super().save(*args, **kwargs)

    def __str__(self):
        return self.title


class GalleryMedia(models.Model):
    class MediaType(models.TextChoices):
        IMAGE = "image", "Foto"
        VIDEO = "video", "Video"
        LINK = "link", "Tautan media"
    album = models.ForeignKey(GalleryAlbum, on_delete=models.CASCADE, related_name="media")
    title = models.CharField(max_length=180)
    description = models.CharField(max_length=300, blank=True)
    media_type = models.CharField(max_length=8, choices=MediaType.choices, default=MediaType.IMAGE)
    media_url = models.URLField("URL media yang disetujui", validators=[HTTPS_URL])
    published = models.BooleanField(default=False)

    def __str__(self):
        return self.title


class AreaProfile(models.Model):
    title = models.CharField(max_length=180, default="Tentang Area 1")
    body = models.TextField()
    contact_email = models.EmailField(blank=True)
    updated_at = models.DateTimeField(auto_now=True)

    def __str__(self):
        return self.title


class AuditLog(models.Model):
    actor = models.ForeignKey(settings.AUTH_USER_MODEL, null=True, on_delete=models.SET_NULL, related_name="portal_audit_entries")
    action = models.CharField(max_length=48)
    object_type = models.CharField(max_length=100)
    object_id = models.CharField(max_length=64, blank=True)
    object_label = models.CharField(max_length=255, blank=True)
    details = models.JSONField(default=dict, blank=True)
    created_at = models.DateTimeField(auto_now_add=True, db_index=True)

    class Meta:
        ordering = ("-created_at",)

    def __str__(self):
        return f"{self.actor} · {self.action} · {self.object_label}"
