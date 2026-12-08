from decimal import Decimal, ROUND_HALF_UP
from django.db import models
from django.utils import timezone


class Elev(models.Model):
    nume = models.CharField(max_length=100)
    prenume = models.CharField(max_length=100)
    poza = models.ImageField(upload_to='copii/', blank=True, null=True)
    scoala = models.CharField(max_length=200, blank=True, default='')
    clasa = models.CharField(max_length=50, help_text="Ex: Clasa a III-a B sau Clasa a VII-a A")
    diriginte = models.CharField(max_length=150, blank=True, default='')
    data_nasterii = models.DateField(blank=True, null=True)
    culoare_accent = models.CharField(max_length=7, default='#3b82f6')
    este_implicit = models.BooleanField(default=False)
    creat_la = models.DateTimeField(auto_now_add=True)

    class Meta:
        verbose_name = "Copil / Elev"
        verbose_name_plural = "Copii / Elevi"
        ordering = ['-este_implicit', 'prenume']

    def __str__(self):
        return f"{self.prenume} {self.nume} ({self.clasa})"

    @property
    def nume_complet(self):
        return f"{self.prenume} {self.nume}"

    @property
    def initiale(self):
        p = self.prenume[0].upper() if self.prenume else ''
        n = self.nume[0].upper() if self.nume else ''
        return f"{p}{n}"

    def save(self, *args, **kwargs):
        if self.este_implicit:
            Elev.objects.exclude(pk=self.pk).update(este_implicit=False)
        elif not Elev.objects.exclude(pk=self.pk).exists():
            self.este_implicit = True
        super().save(*args, **kwargs)


class AnScolar(models.Model):
    nume = models.CharField(max_length=50, unique=True, help_text="Ex: 2026-2027")
    data_start = models.DateField()
    data_sfarsit = models.DateField()
    este_activ = models.BooleanField(default=True)
    prag_absente_purtare = models.PositiveIntegerField(
        default=20,
        help_text="Număr absențe nemotivate la care scade nota la purtare"
    )
    rotunjire_medie = models.BooleanField(
        default=True,
        help_text="Rotunjește media anuală la număr întreg (ex: 9.50 -> 10)"
    )

    class Meta:
        verbose_name = "An Școlar"
        verbose_name_plural = "Ani Școlari"
        ordering = ['-data_start']

    def __str__(self):
        return self.nume

    def save(self, *args, **kwargs):
        if self.este_activ:
            AnScolar.objects.exclude(pk=self.pk).update(este_activ=False)
        elif not AnScolar.objects.exclude(pk=self.pk).exists():
            self.este_activ = True
        super().save(*args, **kwargs)


class Modul(models.Model):
    an_scolar = models.ForeignKey(AnScolar, on_delete=models.CASCADE, related_name='module')
    numar = models.PositiveIntegerField(help_text="1, 2, 3, 4 sau 5")
    nume = models.CharField(max_length=100, help_text="Ex: Modulul 1")
    data_start = models.DateField()
    data_sfarsit = models.DateField()

    class Meta:
        verbose_name = "Modul"
        verbose_name_plural = "Module"
        ordering = ['an_scolar', 'numar']
        unique_together = ('an_scolar', 'numar')

    def __str__(self):
        return f"{self.nume} ({self.an_scolar.nume})"

    @property
    def este_curent(self):
        azi = timezone.localdate()
        return self.data_start <= azi <= self.data_sfarsit


class EvenimentCalendar(models.Model):
    TIP_CHOICES = [
        ('vacanta', 'Vacanță școlară'),
        ('sarbatoare', 'Sărbătoare legală / Zi liberă'),
        ('scoala_altfel', 'Școala Altfel / Săptămâna Verde'),
        ('evaluare', 'Evaluare / Test / Teză'),
        ('sedinta', 'Ședință cu părinții / Activitate'),
    ]

    an_scolar = models.ForeignKey(AnScolar, on_delete=models.CASCADE, related_name='evenimente')
    elev = models.ForeignKey(
        Elev, on_delete=models.CASCADE, related_name='evenimente',
        blank=True, null=True,
        help_text="Lasă gol dacă se aplică tuturor copiilor (ex: vacanță națională)"
    )
    titlu = models.CharField(max_length=150)
    tip = models.CharField(max_length=20, choices=TIP_CHOICES, default='vacanta')
    data_start = models.DateField()
    data_sfarsit = models.DateField(blank=True, null=True)
    descriere = models.TextField(blank=True, default='')

    class Meta:
        verbose_name = "Eveniment / Vacanță"
        verbose_name_plural = "Evenimente & Vacanțe"
        ordering = ['data_start']

    def __str__(self):
        return f"{self.titlu} ({self.get_tip_display()})"

    def save(self, *args, **kwargs):
        if not self.data_sfarsit:
            self.data_sfarsit = self.data_start
        super().save(*args, **kwargs)

    @property
    def blocheaza_orele(self):
        return self.tip in ('vacanta', 'sarbatoare')


class Materie(models.Model):
    SISTEM_NOTARE = [
        ('numeric', 'Note (1 - 10)'),
        ('calificativ', 'Calificative (FB / B / S / I)'),
    ]

    elev = models.ForeignKey(Elev, on_delete=models.CASCADE, related_name='materii')
    an_scolar = models.ForeignKey(AnScolar, on_delete=models.CASCADE, related_name='materii')
    nume = models.CharField(max_length=120)
    prescurtare = models.CharField(max_length=12, blank=True, default='')
    profesor = models.CharField(max_length=120, blank=True, default='')
    sistem_notare = models.CharField(max_length=15, choices=SISTEM_NOTARE, default='numeric')
    culoare = models.CharField(max_length=7, default='#6366f1')
    note_minime = models.PositiveIntegerField(default=3, help_text="Număr minim recomandat de note")
    activa = models.BooleanField(default=True)
    adservio_id = models.CharField(max_length=50, blank=True, null=True, db_index=True)

    class Meta:
        verbose_name = "Materie"
        verbose_name_plural = "Materii"
        ordering = ['nume']

    def __str__(self):
        return f"{self.nume} - {self.elev.prenume}"

    def save(self, *args, **kwargs):
        if not self.prescurtare:
            self.prescurtare = self.nume[:4].upper()
        super().save(*args, **kwargs)

    def calculeaza_medie(self):
        note = self.note.all()
        if not note.exists():
            return None
        if self.sistem_notare == 'numeric':
            valori = [n.valoare_numerica for n in note if n.valoare_numerica is not None]
            if not valori:
                return None
            media_exacta = Decimal(sum(valori)) / Decimal(len(valori))
            return media_exacta.quantize(Decimal('0.01'), rounding=ROUND_HALF_UP)
        else:
            ordine = {'FB': 4, 'B': 3, 'S': 2, 'I': 1}
            invers = {4: 'FB', 3: 'B', 2: 'S', 1: 'I'}
            valori = [ordine[n.calificativ] for n in note if n.calificativ in ordine]
            if not valori:
                return None
            media_rot = int(Decimal(sum(valori) / len(valori)).quantize(Decimal('1'), rounding=ROUND_HALF_UP))
            return invers.get(media_rot, 'B')


class Orar(models.Model):
    ZILE_CHOICES = [
        (1, 'Luni'),
        (2, 'Marți'),
        (3, 'Miercuri'),
        (4, 'Joi'),
        (5, 'Vineri'), (6, 'Sâmbătă'), (7, 'Duminică'),
    ]

    elev = models.ForeignKey(Elev, on_delete=models.CASCADE, related_name='orar')
    an_scolar = models.ForeignKey(AnScolar, on_delete=models.CASCADE, related_name='orar')
    zi_saptamana = models.PositiveSmallIntegerField(choices=ZILE_CHOICES)
    ora_start = models.TimeField()
    ora_sfarsit = models.TimeField()
    materie = models.ForeignKey(Materie, on_delete=models.CASCADE, related_name='ore_orar')
    sala = models.CharField(max_length=50, blank=True, default='')
    adservio_id = models.CharField(max_length=50, blank=True, null=True, unique=True)
    SAPT_CHOICES = [('toate', 'Toate săptămânile'), ('impara', 'Săptămână Impară (S1, S3...)'), ('para', 'Săptămână Pară (S2, S4...)')]
    saptamana_tip = models.CharField(max_length=10, choices=SAPT_CHOICES, default='toate', verbose_name='Săptămâna')

    class Meta:
        verbose_name = "Oră în Orar"
        verbose_name_plural = "Orar"
        ordering = ['zi_saptamana', 'ora_start']

    def __str__(self):
        return f"{self.get_zi_saptamana_display()} {self.ora_start.strftime('%H:%M')} - {self.materie.nume}"


class Nota(models.Model):
    TIP_EVALUARE = [
        ('oral', 'Răspuns oral'),
        ('test', 'Test / Lucrare scrisă'),
        ('proiect', 'Proiect / Portofoliu'),
        ('tema', 'Temă / Activitate clasă'),
        ('evaluare', 'Evaluare sumativă'),
    ]
    CALIFICATIVE = [
        ('FB', 'Foarte Bine (FB)'),
        ('B', 'Bine (B)'),
        ('S', 'Suficient (S)'),
        ('I', 'Insuficient (I)'),
    ]

    elev = models.ForeignKey(Elev, on_delete=models.CASCADE, related_name='note')
    materie = models.ForeignKey(Materie, on_delete=models.CASCADE, related_name='note')
    data = models.DateField(default=timezone.localdate)
    valoare_numerica = models.PositiveSmallIntegerField(blank=True, null=True)
    calificativ = models.CharField(max_length=5, choices=CALIFICATIVE, blank=True, default='')
    tip = models.CharField(max_length=20, choices=TIP_EVALUARE, default='oral')
    observatii = models.CharField(max_length=255, blank=True, default='')
    adservio_id = models.CharField(max_length=50, blank=True, null=True, unique=True)
    creat_la = models.DateTimeField(auto_now_add=True)

    class Meta:
        verbose_name = "Notă"
        verbose_name_plural = "Note"
        ordering = ['-data', '-creat_la']

    def __str__(self):
        val = self.valoare_numerica if self.valoare_numerica is not None else self.calificativ
        return f"{self.materie.nume}: {val} ({self.data})"

    @property
    def afisare(self):
        if self.materie.sistem_notare == 'numeric' and self.valoare_numerica is not None:
            return str(self.valoare_numerica)
        return self.calificativ or '-'

    @property
    def culoare_badge(self):
        if self.materie.sistem_notare == 'numeric' and self.valoare_numerica is not None:
            if self.valoare_numerica >= 8:
                return 'emerald'
            elif self.valoare_numerica >= 5:
                return 'amber'
            return 'rose'
        if self.calificativ == 'FB':
            return 'emerald'
        elif self.calificativ in ('B', 'S'):
            return 'amber'
        return 'rose'


class Absenta(models.Model):
    STATUS_CHOICES = [
        ('nemotivata', 'Nemotivată'),
        ('motivata', 'Motivată'),
    ]

    elev = models.ForeignKey(Elev, on_delete=models.CASCADE, related_name='absente')
    materie = models.ForeignKey(Materie, on_delete=models.CASCADE, related_name='absente')
    data = models.DateField(default=timezone.localdate)
    status = models.CharField(max_length=15, choices=STATUS_CHOICES, default='nemotivata')
    motiv = models.CharField(max_length=255, blank=True, default='', help_text="Ex: Scutire medicală, cerere părinte")
    document_scutire = models.FileField(upload_to='scutiri/', blank=True, null=True)
    adservio_id = models.CharField(max_length=50, blank=True, null=True, unique=True)
    creat_la = models.DateTimeField(auto_now_add=True)

    class Meta:
        verbose_name = "Absență"
        verbose_name_plural = "Absențe"
        ordering = ['-data', '-creat_la']

    def __str__(self):
        return f"Absență {self.materie.nume} - {self.data} ({self.get_status_display()})"


class SetariSecuritate(models.Model):
    pin_activ = models.BooleanField(default=False, verbose_name="Protecție PIN activă")
    pin_cod = models.CharField(max_length=16, default="1234", verbose_name="Cod PIN (4-16 caractere)")
    FORMAT_CHOICES = [
        ('d.m.Y', '07.12.2026 (ZZ.LL.AAAA)'),
        ('d/m/Y', '07/12/2026 (ZZ/LL/AAAA)'),
        ('Y-m-d', '2026-12-07 (AAAA-LL-ZZ)'),
        ('d M Y', '07 dec. 2026 (ZZ lună AAAA)'),
    ]
    format_data = models.CharField(max_length=16, choices=FORMAT_CHOICES, default='d.m.Y', verbose_name='Format afișare dată')
    ZILE_STUDIU_CHOICES = [(5, '5 zile (Luni – Vineri)'), (7, '7 zile (Luni – Duminică)')]
    zile_studiu = models.IntegerField(choices=ZILE_STUDIU_CHOICES, default=5, verbose_name='Zile de studiu pe săptămână')
    adservio_sync_activ = models.BooleanField(default=True, verbose_name='Sincronizare automată Adservio')
    adservio_sync_ora = models.TimeField(default='14:00', verbose_name='Ora sincronizării zilnice')
    adservio_ultima_sincronizare = models.DateTimeField(blank=True, null=True)
    adservio_ultimul_status = models.CharField(max_length=255, blank=True, default='')

    class Meta:
        verbose_name = "Setări Securitate"
        verbose_name_plural = "Setări Securitate"

    @classmethod
    def get_solo(cls):
        obj, _ = cls.objects.get_or_create(pk=1)
        return obj



