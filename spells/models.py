from django.db import models
from django.contrib.auth.models import User
from django.utils import timezone
import uuid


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
        ('draft', 'Chernovik'),
        ('pool', 'Pulda'),
        ('assigned', 'Berilgen'),
        ('owned', 'Iemdegen'),
        ('in_pool', 'Pulda'),
    ]

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    serial_number = models.CharField(max_length=20, unique=True, blank=True)

    # Content
    title = models.CharField(max_length=200)
    content = models.TextField()
    image = models.ImageField(upload_to='ideas/%Y/%m/', blank=True, null=True)
    spell = models.CharField(max_length=50, blank=True, default='')

    # Ownership
    original_author = models.ForeignKey(User, on_delete=models.SET_NULL, null=True, related_name='original_ideas')
    current_owner = models.ForeignKey(User, on_delete=models.SET_NULL, null=True, related_name='owned_ideas')

    # Boomerang Spell
    boomerang = models.BooleanField(default=False)
    original_owner = models.ForeignKey(User, null=True, blank=True, on_delete=models.SET_NULL, related_name='boomerang_ideas')
    boomerang_count = models.IntegerField(default=0)
    # Бас тартқан адамға бұл идея қайта түспейді
    refused_by = models.ManyToManyField(User, blank=True, related_name='refused_ideas')

    # Status
    status = models.CharField(max_length=20, choices=STATUS_CHOICES, default='draft')
    is_sealed = models.BooleanField(default=False)
    is_validated = models.BooleanField(default=False)
    is_anonymous = models.BooleanField(default=False)
    version = models.IntegerField(default=1)

    # Timestamps
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)
    sealed_at = models.DateTimeField(null=True, blank=True)
    validated_at = models.DateTimeField(null=True, blank=True)
    scheduled_at = models.DateTimeField(null=True, blank=True)

    # Statistics
    view_count = models.IntegerField(default=0)
    exchange_count = models.IntegerField(default=0)
    development_count = models.IntegerField(default=0)

    class Meta:
        ordering = ['-created_at']

    def __str__(self):
        return f"{self.serial_number}: {self.title}"

    def save(self, *args, **kwargs):
        if not self.serial_number:
            last_idea = Idea.objects.order_by('-created_at').first()
            if last_idea and last_idea.serial_number:
                try:
                    last_num = int(last_idea.serial_number.split('-')[1])
                    new_num = last_num + 1
                except Exception:
                    new_num = 1
            else:
                new_num = 1
            self.serial_number = f'ID-{str(new_num).zfill(4)}'
        super().save(*args, **kwargs)

    @property
    def author_label(self):
        if self.is_anonymous or not self.original_author:
            return 'Анонимді'
        return self.original_author.username

    @property
    def spells(self):
        """Идеяға салынған заклинаниелер: anonymous, boomerang, shield."""
        return [s for s in self.spell.split(',') if s]

    @property
    def kind(self):
        """Идеяның түрі: белгісі мен түсі _kind.html және theme.css ішінде."""
        if self.is_anonymous:
            return 'shadow'
        versions = self.versions.filter(branch=None).count()  # тек негізгі тармақ
        if versions > 2:
            return 'collab'
        if versions == 2:
            return 'developed'
        return 'capsule' if self.scheduled_at else 'original'

    def seal(self):
        if not self.is_sealed:
            self.is_sealed = True
            self.sealed_at = timezone.now()
            self.status = 'pool'
            self.save()

    def validate(self):
        if not self.is_validated:
            self.is_validated = True
            self.validated_at = timezone.now()
            self.save()


class Branch(models.Model):
    """Тармақ: біреудің дамытқан нұсқасы. Авторы біріктіргенше негізгі мәтінге тимейді."""
    STATUS_CHOICES = [('open', 'Ashyq'), ('merged', 'Biriktirildi'), ('closed', 'Zhabyldy')]
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    idea = models.ForeignKey(Idea, on_delete=models.CASCADE, related_name='branches')
    name = models.CharField(max_length=40)
    owner = models.ForeignKey(User, on_delete=models.SET_NULL, null=True, related_name='branches')
    is_anonymous = models.BooleanField(default=False)
    base = models.ForeignKey('IdeaVersion', on_delete=models.CASCADE, related_name='+')
    status = models.CharField(max_length=10, choices=STATUS_CHOICES, default='open')
    created_at = models.DateTimeField(auto_now_add=True)
    closed_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        ordering = ['created_at']
        constraints = [models.UniqueConstraint(fields=['idea', 'name'], name='branch_name_per_idea')]

    def __str__(self):
        return f"{self.idea.serial_number}/{self.name}"

    def close(self, status):
        self.status = status
        self.closed_at = timezone.now()
        self.save(update_fields=['status', 'closed_at'])


class IdeaVersion(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    idea = models.ForeignKey(Idea, on_delete=models.CASCADE, related_name='versions')
    version_number = models.IntegerField(default=1)
    title = models.CharField(max_length=200)
    content = models.TextField()
    changes = models.JSONField(default=dict, blank=True)
    modified_by = models.ForeignKey(User, on_delete=models.SET_NULL, null=True)
    created_at = models.DateTimeField(auto_now_add=True)
    # Git: branch бос болса — негізгі тармақ
    branch = models.ForeignKey(Branch, on_delete=models.CASCADE, null=True, blank=True, related_name='commits')
    parent = models.ForeignKey('self', on_delete=models.SET_NULL, null=True, blank=True, related_name='+')
    merge_parent = models.ForeignKey('self', on_delete=models.SET_NULL, null=True, blank=True, related_name='+')
    sha = models.CharField(max_length=40, blank=True, default='', db_index=True)

    class Meta:
        ordering = ['version_number']

    def __str__(self):
        return f"{self.idea.serial_number} v{self.version_number}"


class Comment(models.Model):
    COMMENT_TYPES = [
        ('inline', 'Inline'),
        ('newline', 'New Line'),
    ]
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
    STATUS_CHOICES = [('pending', 'Kutude'), ('completed', 'Ayaqtaldy'), ('developed', 'Damytyldy')]
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    idea = models.ForeignKey(Idea, on_delete=models.CASCADE, related_name='exchanges')
    giver = models.ForeignKey(User, on_delete=models.CASCADE, related_name='given_exchanges')
    receiver = models.ForeignKey(User, on_delete=models.CASCADE, related_name='received_exchanges')
    status = models.CharField(max_length=20, choices=STATUS_CHOICES, default='completed')
    created_at = models.DateTimeField(auto_now_add=True)

    def __str__(self):
        return f"{self.giver.username} -> {self.receiver.username}: {self.idea.serial_number}"


class Notification(models.Model):
    TYPES = [
        ('idea_received', 'Ideya aldynyz'),
        ('idea_developed', 'Ideyangyz damytyldy'),
        ('comment_added', 'Commentariy qosyldy'),
        ('branch_merged', 'Tarmaq biriktirildi'),
        ('branch_closed', 'Tarmaq zhabyldy'),
    ]
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    user = models.ForeignKey(User, on_delete=models.CASCADE, related_name='notifications')
    notification_type = models.CharField(max_length=30, choices=TYPES)
    title = models.CharField(max_length=200)
    message = models.TextField()
    related_idea = models.ForeignKey(Idea, on_delete=models.CASCADE, null=True, blank=True)
    related_user = models.ForeignKey(User, on_delete=models.SET_NULL, null=True, blank=True, related_name='notification_from')
    is_read = models.BooleanField(default=False)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['-created_at']

    def __str__(self):
        return f"{self.user.username}: {self.title}"


class ValidationLog(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    idea = models.ForeignKey(Idea, on_delete=models.CASCADE, related_name='validation_logs')
    passed = models.BooleanField(default=False)
    bad_words_found = models.BooleanField(default=False)
    plagiarism_detected = models.BooleanField(default=False)
    details = models.JSONField(default=dict, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    def __str__(self):
        status = 'OK' if self.passed else 'FAIL'
        return f"Validation: {self.idea.serial_number} - {status}"
