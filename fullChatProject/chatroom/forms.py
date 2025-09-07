from django import forms

from groups.models import Group
from users.models import CustomUser


class CreateGroupForm(forms.ModelForm):
    members = forms.ModelMultipleChoiceField(
        queryset=CustomUser.objects.all(),
        widget=forms.CheckboxSelectMultiple,
        required=True,
        label="Member",
        help_text="Select at least one member"
    )

    class Meta:
        model = Group
        fields = ['name', 'avatar', 'members']
        labels = {
            'name': 'Group Name',
            'avatar': 'Group Avatar',
        }

        help_texts = {
            'name': 'Group name should be unique.',
            'avatar': 'Group avatar is optional.',
        }

    def clean_name(self):
        name = self.cleaned_data['name']
        if Group.objects.filter(name=name).exists():
            raise forms.ValidationError("Group name has been taken before")
        return name

    def clean_members(self):
        members = self.cleaned_data['members']
        if not members:
            raise forms.ValidationError("At least one member is required")
        return members
