from django.core.files.base import ContentFile
from django.urls import reverse

from .base import PEBaseTestCase, known_bug


class PosterDownloadTest(PEBaseTestCase):
    def attach_poster(self, event):
        data = event.data
        data.poster.save("locandina.pdf", ContentFile(b"%PDF-1.4 test"), save=True)
        return data

    def url(self, event):
        return reverse("pe_management:download_event_poster", kwargs={"event_id": event.pk})

    def test_approved_event_poster_is_public(self):
        event = self.make_approved_event()
        self.attach_poster(event)
        response = self.client.get(self.url(event))
        self.assertEqual(response.status_code, 200)

    def test_draft_poster_requires_login(self):
        event = self.make_event()
        self.make_data(event)
        self.attach_poster(event)
        self.assertEqual(self.client.get(self.url(event)).status_code, 403)

    def test_draft_poster_visible_to_referent(self):
        event = self.make_event()
        self.make_data(event)
        self.attach_poster(event)
        self.login(self.referent)
        self.assertEqual(self.client.get(self.url(event)).status_code, 200)

    def test_draft_poster_hidden_to_other_user(self):
        event = self.make_event()
        self.make_data(event)
        self.attach_poster(event)
        self.login(self.other_user)
        self.assertEqual(self.client.get(self.url(event)).status_code, 403)

    def test_draft_poster_visible_to_structure_operator(self):
        event = self.make_event()
        self.make_data(event)
        self.attach_poster(event)
        self.login(self.operator)
        self.assertEqual(self.client.get(self.url(event)).status_code, 200)

    @known_bug(
        "download_event_poster confronta data.involved_personnel (un manager "
        "M2M) con request.user: il confronto è sempre falso e il personale "
        "coinvolto non può scaricare la locandina di eventi non approvati."
    )
    def test_draft_poster_visible_to_involved_personnel(self):
        event = self.make_event()
        data = self.make_data(event)
        data.involved_personnel.add(self.involved)
        self.attach_poster(event)
        self.login(self.involved)
        self.assertEqual(self.client.get(self.url(event)).status_code, 200)

    def test_event_without_poster_404(self):
        event = self.make_approved_event()
        self.assertEqual(self.client.get(self.url(event)).status_code, 404)

    @known_bug(
        "template.utils.download_file chiama magic.from_file prima di "
        "verificare l'esistenza del file: se il file manca sul disco solleva "
        "un'eccezione (errore 500) invece di restituire None/404."
    )
    def test_poster_missing_on_disk(self):
        import os

        event = self.make_approved_event()
        data = self.attach_poster(event)
        os.remove(data.poster.path)
        self.client.raise_request_exception = False
        response = self.client.get(self.url(event))
        self.assertEqual(response.status_code, 404)
