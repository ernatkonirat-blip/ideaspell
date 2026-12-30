from django.contrib import admin
from .models import Branch, Idea, IdeaVersion, Comment, Exchange, Notification, UserProfile, ValidationLog

@admin.register(UserProfile)
class UserProfileAdmin(admin.ModelAdmin):
    list_display = ['user', 'nickname', 'full_name', 'phone', 'total_ideas_created', 'total_exchanges']
    search_fields = ['nickname', 'full_name', 'phone']
    list_filter = ['phone_verified', 'created_at']

@admin.register(Idea)
class IdeaAdmin(admin.ModelAdmin):
    list_display = ['serial_number', 'title', 'original_author', 'current_owner', 'status', 'is_sealed', 'version', 'created_at']
    search_fields = ['serial_number', 'title', 'content']
    list_filter = ['status', 'is_sealed', 'is_validated', 'created_at']
    readonly_fields = ['id', 'serial_number', 'created_at', 'updated_at', 'sealed_at', 'validated_at']

@admin.register(IdeaVersion)
class IdeaVersionAdmin(admin.ModelAdmin):
    list_display = ['idea', 'version_number', 'modified_by', 'created_at']
    search_fields = ['idea__serial_number', 'title']
    list_filter = ['created_at']
    readonly_fields = ['id', 'created_at']

@admin.register(Branch)
class BranchAdmin(admin.ModelAdmin):
    list_display = ['idea', 'name', 'owner', 'status', 'created_at']
    list_filter = ['status', 'created_at']

@admin.register(Comment)
class CommentAdmin(admin.ModelAdmin):
    list_display = ['author', 'idea_version', 'comment_type', 'resolved', 'created_at']
    search_fields = ['text', 'author__username']
    list_filter = ['comment_type', 'resolved', 'created_at']
    readonly_fields = ['id', 'created_at']

@admin.register(Exchange)
class ExchangeAdmin(admin.ModelAdmin):
    list_display = ['idea', 'giver', 'receiver', 'status', 'created_at']
    search_fields = ['idea__serial_number', 'giver__username', 'receiver__username']
    list_filter = ['status', 'created_at']
    readonly_fields = ['id', 'created_at']

@admin.register(Notification)
class NotificationAdmin(admin.ModelAdmin):
    list_display = ['user', 'notification_type', 'title', 'is_read', 'created_at']
    search_fields = ['user__username', 'title', 'message']
    list_filter = ['notification_type', 'is_read', 'created_at']
    readonly_fields = ['id', 'created_at']
    actions = ['mark_as_read']
    
    def mark_as_read(self, request, queryset):
        queryset.update(is_read=True)
    mark_as_read.short_description = "Оқылды деп белгіле"

@admin.register(ValidationLog)
class ValidationLogAdmin(admin.ModelAdmin):
    list_display = ['idea', 'passed', 'bad_words_found', 'plagiarism_detected', 'created_at']
    search_fields = ['idea__serial_number']
    list_filter = ['passed', 'bad_words_found', 'plagiarism_detected', 'created_at']
    readonly_fields = ['id', 'created_at']