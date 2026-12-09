import unittest
from datetime import date
from unittest.mock import patch
from robot.brain.greeting_calendar import calendar_greeting,BIRTHDAY

class CalendarTests(unittest.TestCase):
    def test_birthday_boundaries(self):
        for day,expected in [(1,''),(2,'soon'),(7,'soon'),(8,'celebrate'),(9,'celebrate'),(10,'after'),(16,'after'),(17,'')]:
            result=calendar_greeting('Papa','fr',date(2026,12,day))
            if expected:self.assertIn(result,BIRTHDAY['fr'][expected])
            else:self.assertEqual(result,'')
    def test_names_and_language(self):
        for name,month,day in [('papa',11,23),('maman',8,11),('Oscar',2,3),('Basile',1,2),('Félix',2,12)]:
            self.assertTrue(calendar_greeting(name,'en',date(2026,month,day)).endswith(tuple(BIRTHDAY['en']['name_day'])))
        self.assertEqual(calendar_greeting('Oscar','fr',date(2026,12,9)),'')
    def test_holidays(self):
        for month,day in [(12,24),(12,25),(12,31),(1,1)]:
            self.assertTrue(calendar_greeting('Oscar','fr',date(2026,month,day)))
        self.assertEqual(calendar_greeting('Oscar','fr',date(2026,12,26)),'')
    def test_overlap(self):
        self.assertTrue(calendar_greeting('Oscar','en',date(2026,2,3)).endswith(tuple(BIRTHDAY['en']['name_day'])))
if __name__=='__main__':unittest.main()
