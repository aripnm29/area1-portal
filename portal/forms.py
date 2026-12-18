from django import forms

from .models import AreaProfile, EmployeeBirthday, Event, GalleryAlbum, GalleryMedia, NewsItem, PerformanceIndicator


class StyledModelForm(forms.ModelForm):
    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        for name, field in self.fields.items():
            bound_field = self[name]
            old = field.widget.attrs.get("class", "")
            is_checkbox = isinstance(field.widget, forms.CheckboxInput)
            if is_checkbox:
                classes = [name for name in old.split() if name != "form-control"]
                classes.append("check-input")
                field.widget.attrs["class"] = " ".join(classes)
            else:
                field.widget.attrs["class"] = f"{old} form-control".strip()
            field.widget.attrs.setdefault("id", f"id_{name}")
            if field.required and not is_checkbox:
                field.widget.attrs["aria-required"] = "true"
            described_by = []
            if field.help_text:
                described_by.append(f"id_{name}-help")
            if bound_field.errors:
                field.widget.attrs["aria-invalid"] = "true"
                described_by.append(f"id_{name}-error")
            if described_by:
                field.widget.attrs["aria-describedby"] = " ".join(described_by)


class NewsItemForm(StyledModelForm):
    class Meta:
        model = NewsItem
        fields = ("title", "summary", "body", "category", "image_url", "featured", "status", "publish_at")
        widgets = {"body": forms.Textarea(attrs={"rows": 7}), "publish_at": forms.DateTimeInput(attrs={"type": "datetime-local"}, format="%Y-%m-%dT%H:%M")}


class PerformanceIndicatorForm(StyledModelForm):
    class Meta:
        model = PerformanceIndicator
        fields = ("code", "name", "definition", "unit", "owner", "direction", "public_approved", "warning_threshold", "target_threshold", "active")
        widgets = {"definition": forms.Textarea(attrs={"rows": 4})}

    def clean(self):
        cleaned = super().clean()
        warning = cleaned.get("warning_threshold")
        target = cleaned.get("target_threshold")
        if warning is not None and target is not None and warning > target:
            self.add_error("warning_threshold", "Ambang perhatian tidak boleh lebih tinggi dari ambang target.")
        return cleaned


class EmployeeBirthdayForm(StyledModelForm):
    class Meta:
        model = EmployeeBirthday
        fields = ("display_name", "employee_number", "position", "region", "birthday_month", "birthday_day", "photo", "active", "publication_approved", "consent_reference")
        labels = {"display_name": "Nama karyawan"}
        help_texts = {
            "employee_number": "Opsional; hanya untuk pengelolaan internal dan tidak ditampilkan ke publik.",
            "birthday_month": "Data ini otomatis menjadi sumber Birthday Corner setelah publikasi disetujui.",
            "photo": "Opsional. JPG, PNG, atau WebP, maksimal 5 MB. Foto hanya tampil jika publikasi ulang tahun disetujui.",
            "consent_reference": "Wajib diisi jika data ulang tahun dan foto akan ditampilkan ke publik.",
        }
        widgets = {
            "birthday_month": forms.Select(),
            "birthday_day": forms.NumberInput(attrs={"min": 1, "max": 31, "inputmode": "numeric"}),
            "photo": forms.ClearableFileInput(attrs={"accept": "image/jpeg,image/png,image/webp"}),
        }

    def clean_photo(self):
        photo = self.cleaned_data.get("photo")
        # Saat mengubah data tanpa memilih foto baru, Django memberi nilai
        # ImageFieldFile dari instance. Validasi format hanya untuk unggahan baru.
        if not self.files.get(self.add_prefix("photo")):
            return photo
        if not photo or not getattr(photo, "file", None):
            return photo
        image = getattr(photo, "image", None)
        if image is None:
            raise forms.ValidationError("Foto tidak dapat dibaca. Pilih ulang file gambar.")
        if image.format not in {"JPEG", "PNG", "WEBP"}:
            raise forms.ValidationError("Gunakan foto JPG, PNG, atau WebP.")
        extension = photo.name.rsplit(".", 1)[-1].lower() if "." in photo.name else ""
        valid_extensions = {"JPEG": {"jpg", "jpeg"}, "PNG": {"png"}, "WEBP": {"webp"}}
        if extension not in valid_extensions[image.format]:
            raise forms.ValidationError("Ekstensi file harus sesuai dengan format foto.")
        if image.width > 8000 or image.height > 8000 or image.width * image.height > 40_000_000:
            raise forms.ValidationError("Resolusi foto terlalu besar. Maksimal 8.000 × 8.000 piksel dan 40 megapiksel.")
        return photo

    def clean(self):
        cleaned = super().clean()
        if cleaned.get("publication_approved") and not cleaned.get("consent_reference", "").strip():
            self.add_error("consent_reference", "Catat referensi persetujuan sebelum mengizinkan publikasi.")
        return cleaned


class EventForm(StyledModelForm):
    class Meta:
        model = Event
        fields = ("title", "description", "starts_at", "ends_at", "location", "category", "status")
        widgets = {"description": forms.Textarea(attrs={"rows": 6}), "starts_at": forms.DateTimeInput(attrs={"type": "datetime-local"}, format="%Y-%m-%dT%H:%M"), "ends_at": forms.DateTimeInput(attrs={"type": "datetime-local"}, format="%Y-%m-%dT%H:%M")}


class GalleryAlbumForm(StyledModelForm):
    class Meta:
        model = GalleryAlbum
        fields = ("title", "description", "happened_on", "category", "cover_url", "status")
        widgets = {"description": forms.Textarea(attrs={"rows": 4}), "happened_on": forms.DateInput(attrs={"type": "date"})}


class GalleryMediaForm(StyledModelForm):
    class Meta:
        model = GalleryMedia
        fields = ("album", "title", "description", "media_type", "media_url", "published")


class AreaProfileForm(StyledModelForm):
    class Meta:
        model = AreaProfile
        fields = ("title", "body", "contact_email")
        widgets = {"body": forms.Textarea(attrs={"rows": 9})}


class ImportUploadForm(forms.Form):
    file = forms.FileField(label="File CSV", help_text="Maksimum 2 MB. Header: code,period,region,target,actual,public_approved.")

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["file"].widget.attrs.update({"class": "form-control", "id": "id_file", "accept": ".csv,text/csv", "aria-describedby": "file-help", "aria-required": "true"})

    def clean_file(self):
        file = self.cleaned_data["file"]
        if file.size > 2 * 1024 * 1024:
            raise forms.ValidationError("Ukuran file melebihi batas 2 MB.")
        if not file.name.lower().endswith(".csv"):
            raise forms.ValidationError("Unggah file CSV.")
        return file
