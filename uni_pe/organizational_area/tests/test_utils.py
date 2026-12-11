from django.contrib.auth import get_user_model
from django.test import TestCase

from organizational_area.models import (
    OrganizationalStructure,
    OrganizationalStructureOffice,
    OrganizationalStructureOfficeEmployee,
)
from organizational_area.utils import user_in_office, user_office_structures


class OfficeUtilsTest(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.user = get_user_model().objects.create_user(username="u", password="x")
        cls.s1 = OrganizationalStructure.objects.create(name="S1", slug="s1", unique_code="1")
        cls.s2 = OrganizationalStructure.objects.create(name="S2", slug="s2", unique_code="2")
        cls.office = OrganizationalStructureOffice.objects.create(
            name="Ufficio", slug="ufficio", organizational_structure=cls.s1
        )
        OrganizationalStructureOfficeEmployee.objects.create(
            employee=cls.user, office=cls.office
        )

    def test_user_in_office(self):
        self.assertTrue(user_in_office(self.user, ["ufficio"]))
        self.assertTrue(user_in_office(self.user, ["ufficio"], structure=self.s1))
        self.assertFalse(user_in_office(self.user, ["ufficio"], structure=self.s2))
        self.assertFalse(user_in_office(self.user, ["altro"]))

    def test_empty_office_list(self):
        self.assertFalse(user_in_office(self.user, []))
        self.assertFalse(user_office_structures(self.user, []))

    def test_inactive_structure(self):
        self.s1.is_active = False
        self.s1.save()
        self.assertFalse(user_in_office(self.user, ["ufficio"]))
        self.assertFalse(user_office_structures(self.user, ["ufficio"]).exists())

    def test_user_office_structures(self):
        self.assertEqual(list(user_office_structures(self.user, ["ufficio"])), [self.s1.pk])


class StructureModelTest(TestCase):
    def test_str_and_folders(self):
        s = OrganizationalStructure.objects.create(name="Dip", slug="dip", unique_code="D")
        self.assertEqual(str(s), "Dip")
        self.assertTrue(s.get_folder().endswith("/dip"))
        self.assertTrue(s.get_logo_folder().endswith("/dip"))
        self.assertIsNone(s.get_default_office())
