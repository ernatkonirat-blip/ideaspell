from django import forms
from django.contrib.auth.models import User


class CustomRegisterForm(forms.Form):
    first_name = forms.CharField(max_length=50,  required=True)
    last_name  = forms.CharField(max_length=50,  required=True)
    nickname   = forms.CharField(max_length=50,  required=True)   # UserProfile.nickname
    birth_date = forms.DateField(required=True,
                    widget=forms.DateInput(attrs={'type': 'date'}))
    phone      = forms.CharField(max_length=20,  required=True)
    password1  = forms.CharField(widget=forms.PasswordInput, required=True)

    def clean_nickname(self):
        nickname = self.cleaned_data.get('nickname')
        from .models import UserProfile
        if UserProfile.objects.filter(nickname=nickname).exists():
            raise forms.ValidationError('Бұл никнейм бос емес, басқасын таңда.')
        return nickname

    def clean_password1(self):
        password = self.cleaned_data.get('password1')
        if len(password) < 8:
            raise forms.ValidationError('Құпия сөз кемінде 8 символ болуы керек.')
        return password

    def save(self):
        data = self.cleaned_data
        nickname = data['nickname']

        # Django User жасаймыз (username = nickname)
        user = User.objects.create_user(
            username   = nickname,
            password   = data['password1'],
            first_name = data['first_name'],
            last_name  = data['last_name'],
        )

        # UserProfile барлық өрістерімен жасаймыз
        from .models import UserProfile
        UserProfile.objects.create(
            user       = user,
            full_name  = f"{data['first_name']} {data['last_name']}",
            nickname   = nickname,
            birthdate  = data['birth_date'],
            phone      = data['phone'],
        )

        return user