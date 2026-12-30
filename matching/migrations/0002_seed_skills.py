from django.db import migrations

SKILLS = {"AWS": "Amazon Web Services", "Azure": "", "Linux": "", "Docker": "", "Kubernetes": "k8s",
          "Terraform": "", "Jenkins": "", "GitHub Actions": "", "CloudWatch": "", "IAM": "",
          "Networking": "TCP/IP", "CI/CD": "continuous integration, CICD"}

def seed(apps, editor):
    Skill = apps.get_model("matching", "Skill")
    for name, aliases in SKILLS.items():
        Skill.objects.get_or_create(name=name, defaults={"aliases": aliases})

class Migration(migrations.Migration):
    dependencies = [("matching", "0001_initial")]
    operations = [migrations.RunPython(seed, migrations.RunPython.noop)]
