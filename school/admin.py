from django.contrib import admin
from django.contrib.auth.admin import UserAdmin

from .models import (
    AcademicYear, Attendance, Classroom, Grade, SchoolFee, Student, Subject, Teacher, User,
)


@admin.register(User)
class RoleUserAdmin(UserAdmin):
    list_display = ("username", "email", "role", "is_active")
    list_filter = ("role",)
    fieldsets = UserAdmin.fieldsets + (("Rôle", {"fields": ("role", "phone")}),)


@admin.register(Student)
class StudentAdmin(admin.ModelAdmin):
    list_display = ("matricule", "full_name", "gender", "classroom", "academic_year", "is_active")
    list_filter = ("gender", "classroom", "is_active")
    search_fields = ("matricule", "first_name", "last_name", "parent_name")


for m in (AcademicYear, Classroom, Subject, Teacher, Grade, Attendance, SchoolFee):
    admin.site.register(m)
