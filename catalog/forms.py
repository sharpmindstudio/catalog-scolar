from django import forms
from .models import Elev, AnScolar, Modul, EvenimentCalendar, Materie, Orar, Nota, Absenta


class ElevForm(forms.ModelForm):
    class Meta:
        model = Elev
        fields = ['prenume', 'nume', 'poza', 'scoala', 'clasa', 'diriginte', 'data_nasterii', 'culoare_accent', 'este_implicit']
        widgets = {
            'data_nasterii': forms.DateInput(attrs={'type': 'date'}),
            'culoare_accent': forms.TextInput(attrs={'type': 'color', 'class': 'h-10 w-16 cursor-pointer rounded bg-transparent'}),
        }


class NotaForm(forms.ModelForm):
    class Meta:
        model = Nota
        fields = ['materie', 'data', 'valoare_numerica', 'calificativ', 'tip', 'observatii']
        widgets = {
            'data': forms.DateInput(attrs={'type': 'date'}),
            'valoare_numerica': forms.NumberInput(attrs={'min': 1, 'max': 10, 'placeholder': '1 - 10'}),
            'observatii': forms.TextInput(attrs={'placeholder': 'Ex: Test fracții, răspuns oral...'}),
        }

    def __init__(self, *args, elev=None, an_scolar=None, **kwargs):
        super().__init__(*args, **kwargs)
        if elev and an_scolar:
            self.fields['materie'].queryset = Materie.objects.filter(elev=elev, an_scolar=an_scolar, activa=True)


class AbsentaForm(forms.ModelForm):
    class Meta:
        model = Absenta
        fields = ['materie', 'data', 'status', 'motiv', 'document_scutire']
        widgets = {
            'data': forms.DateInput(attrs={'type': 'date'}),
            'motiv': forms.TextInput(attrs={'placeholder': 'Ex: Scutire medicală, învoire părinte...'}),
        }

    def __init__(self, *args, elev=None, an_scolar=None, **kwargs):
        super().__init__(*args, **kwargs)
        if elev and an_scolar:
            self.fields['materie'].queryset = Materie.objects.filter(elev=elev, an_scolar=an_scolar, activa=True)


class MaterieForm(forms.ModelForm):
    class Meta:
        model = Materie
        fields = ['nume', 'prescurtare', 'profesor', 'sistem_notare', 'culoare', 'note_minime']
        widgets = {
            'culoare': forms.TextInput(attrs={'type': 'color', 'class': 'h-10 w-16 cursor-pointer rounded bg-transparent'}),
        }


class OrarForm(forms.ModelForm):
    class Meta:
        model = Orar
        fields = ['zi_saptamana', 'ora_start', 'ora_sfarsit', 'materie', 'sala', 'saptamana_tip']
        widgets = {
            'ora_start': forms.TimeInput(attrs={'type': 'time'}),
            'ora_sfarsit': forms.TimeInput(attrs={'type': 'time'}),
            'sala': forms.TextInput(attrs={'placeholder': 'Ex: Sala 12 / Lab Info'}),
        }

    def __init__(self, *args, elev=None, an_scolar=None, **kwargs):
        super().__init__(*args, **kwargs)
        if elev and an_scolar:
            self.fields['materie'].queryset = Materie.objects.filter(elev=elev, an_scolar=an_scolar, activa=True)


class EvenimentCalendarForm(forms.ModelForm):
    class Meta:
        model = EvenimentCalendar
        fields = ['titlu', 'tip', 'data_start', 'data_sfarsit', 'elev', 'descriere']
        widgets = {
            'data_start': forms.DateInput(attrs={'type': 'date'}),
            'data_sfarsit': forms.DateInput(attrs={'type': 'date'}),
            'descriere': forms.Textarea(attrs={'rows': 2}),
        }


class ModulForm(forms.ModelForm):
    class Meta:
        model = Modul
        fields = ['numar', 'nume', 'data_start', 'data_sfarsit']
        widgets = {
            'data_start': forms.DateInput(attrs={'type': 'date'}),
            'data_sfarsit': forms.DateInput(attrs={'type': 'date'}),
        }


class AnScolarForm(forms.ModelForm):
    class Meta:
        model = AnScolar
        fields = ['nume', 'data_start', 'data_sfarsit', 'prag_absente_purtare', 'rotunjire_medie', 'este_activ']
        widgets = {
            'data_start': forms.DateInput(attrs={'type': 'date'}),
            'data_sfarsit': forms.DateInput(attrs={'type': 'date'}),
        }



