import uuid

from django.contrib.auth.models import User
from django.db import models
from django.utils import timezone


class UserProfile(models.Model):
    user = models.OneToOneField(User, on_delete=models.CASCADE, related_name='profile')
    full_name = models.CharField(max_length=200, blank=True)
    nickname = models.CharField(max_length=50, unique=True)
    birthdate = models.DateField(null=True, blank=True)
    profession = models.CharField(max_length=100, blank=True)
    phone = models.CharField(max_length=20, blank=True)
    phone_verified = models.BooleanField(default=False)
    bio = models.TextField(blank=True)
    avatar = models.ImageField(upload_to='avatars/', blank=True, null=True)
    total_ideas_created = models.IntegerField(default=0)
    total_exchanges = models.IntegerField(default=0)
    total_developments = models.IntegerField(default=0)
    created_at = models.DateTimeField(auto_now_add=True)

    def __str__(self):
        return f"{self.nickname} ({self.user.username})"


class Idea(models.Model):
    STATUS_CHOICES = [
        ('draft', 'Черновик'),
        ('in_pool', 'Пулда'),
        ('assigned', 'Берілген'),
        ('owned', 'Иемденген'),
    ]
    SPELL_CHOICES = [
        ('', '—'),
        ('anonymous', 'Анонимос'),
        ('boomerang', 'Бумеранг'),
    ]

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    serial_number = models.CharField(max_length=20, unique=True, blank=True)

    # Мазмұны
    title = models.CharField(max_length=200)
    content = models.TextField()
    image = models.ImageField(upload_to='ideas/%Y/%m/', blank=True, null=True)
    associations = models.CharField(max_length=400, blank=True)
    drawing = models.JSONField(default=dict, blank=True)  # картаның артындағы сурет: {w, h, paths, emoji}

    # Иелік
    original_author = models.ForeignKey(User, on_delete=models.SET_NULL, null=True, related_name='original_ideas')
    current_owner = models.ForeignKey(User, on_delete=models.SET_NULL, null=True, related_name='owned_ideas')

    # Күйі
    status = models.CharField(max_length=20, choices=STATUS_CHOICES, default='draft')
    is_sealed = models.BooleanField(default=False)
    is_validated = models.BooleanField(default=False)

    # Заклинаниелер
    spell = models.CharField(max_length=20, choices=SPELL_CHOICES, blank=True, default='')
    is_anonymous = models.BooleanField(default=False)
    boomerang = models.BooleanField(default=False)
    boomerang_count = models.IntegerField(default=0)
    original_owner = models.ForeignKey(User, on_delete=models.SET_NULL, null=True, blank=True,
                                       related_name='boomerang_ideas')
    scheduled_at = models.DateTimeField(null=True, blank=True)

    version = models.IntegerField(default=1)

    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)
    sealed_at = models.DateTimeField(null=True, blank=True)
    validated_at = models.DateTimeField(null=True, blank=True)

    view_count = models.IntegerField(default=0)
    exchange_count = models.IntegerField(default=0)
    development_count = models.IntegerField(default=0)

    class Meta:
        ordering = ['-created_at']

    def __str__(self):
        return f"{self.serial_number}: {self.title}"

    def save(self, *args, **kwargs):
        if not self.serial_number:
            numbers = Idea.objects.values_list('serial_number', flat=True)
            last = max((int(n.split('-')[1]) for n in numbers if '-' in n), default=0)
            self.serial_number = f'ID-{last + 1:04d}'
        super().save(*args, **kwargs)

    def seal(self):
        """Тексеруден өткен идеяға мөр басып, пулға жіберу."""
        now = timezone.now()
        self.is_validated = self.is_sealed = True
        self.validated_at = self.sealed_at = now
        self.status = 'in_pool'
        self.save()

    @property
    def author_name(self):
        if self.is_anonymous:
            return ''
        return self.original_author.username if self.original_author else '—'

    @property
    def short_id(self):
        return self.id.hex[:6].upper()


class IdeaVersion(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    idea = models.ForeignKey(Idea, on_delete=models.CASCADE, related_name='versions')
    version_number = models.IntegerField(default=1)
    title = models.CharField(max_length=200)
    content = models.TextField()
    # {'commit', 'anonymous', 'real_author', 'comments': [{'word', 'text'}], 'attachment'}
    changes = models.JSONField(default=dict, blank=True)
    modified_by = models.ForeignKey(User, on_delete=models.SET_NULL, null=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['version_number']

    def __str__(self):
        return f"{self.idea.serial_number} v{self.version_number}"


class Comment(models.Model):
    COMMENT_TYPES = [('inline', 'Inline'), ('newline', 'New Line')]

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    idea_version = models.ForeignKey(IdeaVersion, on_delete=models.CASCADE, related_name='comments')
    author = models.ForeignKey(User, on_delete=models.CASCADE)
    text = models.TextField()
    comment_type = models.CharField(max_length=20, choices=COMMENT_TYPES, default='inline')
    start_index = models.IntegerField(default=0)
    end_index = models.IntegerField(default=0)
    resolved = models.BooleanField(default=False)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['created_at']

    def __str__(self):
        return f"Comment by {self.author.username} on {self.idea_version}"


class Exchange(models.Model):
    STATUS_CHOICES = [
        ('pending', 'Таңдау күтілуде'),
        ('completed', 'Аяқталды'),
        ('developed', 'Дамытылды'),
    ]

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    idea = models.ForeignKey(Idea, on_delete=models.CASCADE, related_name='exchanges')
    giver = models.ForeignKey(User, on_delete=models.CASCADE, related_name='given_exchanges')
    receiver = models.ForeignKey(User, on_delete=models.CASCADE, related_name='received_exchanges')
    status = models.CharField(max_length=20, choices=STATUS_CHOICES, default='completed')
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['-created_at']

    def __str__(self):
        return f"{self.giver.username} → {self.receiver.username}: {self.idea.serial_number}"


class Notification(models.Model):
    TYPES = [
        ('idea_received', 'Идеяңызды алды'),
        ('idea_developed', 'Идеяңыз дамытылды'),
        ('comment_added', 'Комментарий қосылды'),
    ]

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    user = models.ForeignKey(User, on_delete=models.CASCADE, related_name='notifications')
    notification_type = models.CharField(max_length=30, choices=TYPES)
    title = models.CharField(max_length=200)
    message = models.TextField()
    related_idea = models.ForeignKey(Idea, on_delete=models.CASCADE, null=True, blank=True)
    related_user = models.ForeignKey(User, on_delete=models.SET_NULL, null=True, blank=True,
                                     related_name='notification_from')
    is_read = models.BooleanField(default=False)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['-created_at']

    def __str__(self):
        return f"{self.user.username}: {self.title}"


class ValidationLog(models.Model):
    """Тексеру логтары"""
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    idea = models.ForeignKey(Idea, on_delete=models.CASCADE, related_name='validation_logs')
    passed = models.BooleanField(default=False)
    bad_words_found = models.BooleanField(default=False)
    plagiarism_detected = models.BooleanField(default=False)
    details = models.JSONField(default=dict, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    def __str__(self):
        return f"Validation: {self.idea.serial_number} - {'OK' if self.passed else 'FAIL'}"
