from django.test import TestCase
from django.core.exceptions import ValidationError
from django.utils import timezone
from accounts.models import User
from trips.models import Trip, TripMember, MemberWallet, WalletTransaction
from trips.services import add_advance_money
from expenses.models import Expense, ExpenseCategory, ExpenseDeduction, Settlement
from expenses.services import process_expense_deduction, revert_expense_deduction, calculate_settlements

class ExpenseDeductionAndSettlementTests(TestCase):
    def setUp(self):
        # 1. Create users
        self.user1 = User.objects.create_user(email="rahul@example.com", username="rahul", password="password123", first_name="Rahul")
        self.user2 = User.objects.create_user(email="paraj@example.com", username="paraj", password="password123", first_name="Paraj")
        self.user3 = User.objects.create_user(email="keval@example.com", username="keval", password="password123", first_name="Keval")
        
        # 2. Create Trip
        self.trip = Trip.objects.create(
            name="Manali Trip",
            destination="Manali",
            budget=20000.00,
            start_date=timezone.now().date(),
            end_date=timezone.now().date() + timezone.timedelta(days=5),
            created_by=self.user1
        )
        
        # 3. Create TripMembers & Wallets
        self.member1 = TripMember.objects.create(
            trip=self.trip, user=self.user1, name="Rahul", email=self.user1.email, role='OWNER'
        )
        self.wallet1 = MemberWallet.objects.create(trip_member=self.member1)
        
        self.member2 = TripMember.objects.create(
            trip=self.trip, user=self.user2, name="Paraj", email=self.user2.email, role='MEMBER'
        )
        self.wallet2 = MemberWallet.objects.create(trip_member=self.member2)
        
        self.member3 = TripMember.objects.create(
            trip=self.trip, user=self.user3, name="Keval", email=self.user3.email, role='MEMBER'
        )
        self.wallet3 = MemberWallet.objects.create(trip_member=self.member3)

        # 4. Create Category
        self.category = ExpenseCategory.objects.create(trip=self.trip, name="Food")

    def test_sequential_deduction_and_settlement(self):
        # Add advance money
        add_advance_money(self.member1, 5000.00, "Cash", "Advance")
        add_advance_money(self.member2, 3000.00, "UPI", "Advance")
        add_advance_money(self.member3, 2000.00, "UPI", "Advance")
        
        # Check wallet states
        self.wallet1.refresh_from_db()
        self.wallet2.refresh_from_db()
        self.wallet3.refresh_from_db()
        self.assertEqual(self.wallet1.balance, 5000.00)
        self.assertEqual(self.wallet2.balance, 3000.00)
        self.assertEqual(self.wallet3.balance, 2000.00)
        
        # Create Expense 1: 1500
        expense1 = Expense.objects.create(
            trip=self.trip,
            title="Lunch",
            amount=1500.00,
            date=timezone.now().date(),
            paid_by=self.member1,
            category=self.category
        )
        process_expense_deduction(expense1)
        
        # Verify sequential deduction (Rahul joined first, so it draws from Rahul)
        self.wallet1.refresh_from_db()
        self.wallet2.refresh_from_db()
        self.wallet3.refresh_from_db()
        self.assertEqual(self.wallet1.balance, 3500.00)
        self.assertEqual(self.wallet2.balance, 3000.00)
        self.assertEqual(self.wallet3.balance, 2000.00)
        
        # Create Expense 2: 4500 (Deducts rest 3500 of Rahul and 1000 of Paraj)
        expense2 = Expense.objects.create(
            trip=self.trip,
            title="Train Tickets",
            amount=4500.00,
            date=timezone.now().date(),
            paid_by=self.member2,
            category=self.category
        )
        process_expense_deduction(expense2)
        
        self.wallet1.refresh_from_db()
        self.wallet2.refresh_from_db()
        self.wallet3.refresh_from_db()
        self.assertEqual(self.wallet1.balance, 0.00)
        self.assertEqual(self.wallet2.balance, 2000.00)
        self.assertEqual(self.wallet3.balance, 2000.00)
        
        # Total Spent: 1500 + 4500 = 6000
        # Equal Share (N=3): 6000 / 3 = 2000
        # Deductions:
        # - Rahul: 1500 + 3500 = 5000. Net: 5000 - 2000 = +3000 (Creditor)
        # - Paraj: 0 + 1000 = 1000. Net: 1000 - 2000 = -1000 (Debtor)
        # - Keval: 0 + 0 = 0. Net: 0 - 2000 = -2000 (Debtor)
        # Simplified Settlements:
        # - Keval owes Rahul 2000
        # - Paraj owes Rahul 1000
        settlements = list(Settlement.objects.filter(trip=self.trip))
        self.assertEqual(len(settlements), 2)
        
        keval_settlement = Settlement.objects.filter(from_member=self.member3, to_member=self.member1).first()
        paraj_settlement = Settlement.objects.filter(from_member=self.member2, to_member=self.member1).first()
        
        self.assertIsNotNone(keval_settlement)
        self.assertEqual(keval_settlement.amount, 2000.00)
        
        self.assertIsNotNone(paraj_settlement)
        self.assertEqual(paraj_settlement.amount, 1000.00)

    def test_insufficient_funds_fails(self):
        add_advance_money(self.member1, 100.00, "Cash", "Advance")
        
        # Create Expense: 500 (Insufficient wallet total 100)
        expense = Expense.objects.create(
            trip=self.trip,
            title="Dinner",
            amount=500.00,
            date=timezone.now().date(),
            paid_by=self.member1,
            category=self.category
        )
        
        with self.assertRaises(ValidationError):
            process_expense_deduction(expense)

    def test_revert_deductions_on_delete(self):
        add_advance_money(self.member1, 500.00, "Cash", "Advance")
        
        expense = Expense.objects.create(
            trip=self.trip,
            title="Snacks",
            amount=300.00,
            date=timezone.now().date(),
            paid_by=self.member1,
            category=self.category
        )
        process_expense_deduction(expense)
        
        # Revert expense
        revert_expense_deduction(expense)
        
        self.wallet1.refresh_from_db()
        self.assertEqual(self.wallet1.balance, 500.00)
        self.assertEqual(self.wallet1.money_used, 0.00)
        
        # Confirm transaction deduction records were deleted
        self.assertFalse(ExpenseDeduction.objects.filter(expense=expense).exists())

    def test_out_of_pocket_expense_settlement(self):
        # Create an out-of-pocket expense
        expense = Expense.objects.create(
            trip=self.trip,
            title="Cab Fare",
            amount=1500.00,
            date=timezone.now().date(),
            paid_by=self.member1,
            category=self.category,
            payment_source='OUT_OF_POCKET'
        )
        process_expense_deduction(expense)
        
        # Wallets should be untouched
        self.wallet1.refresh_from_db()
        self.wallet2.refresh_from_db()
        self.assertEqual(self.wallet1.balance, 0.00)
        self.assertEqual(self.wallet2.balance, 0.00)
        
        # Check settlements: 1500 split equally among 3 members = 500 each.
        # Rahul paid 1500 out of pocket. Net: 1500 - 500 = +1000 (receives)
        # Paraj: 0 - 500 = -500 (owes)
        # Keval: 0 - 500 = -500 (owes)
        settlements = list(Settlement.objects.filter(trip=self.trip))
        self.assertEqual(len(settlements), 2)
        
        paraj_settle = Settlement.objects.filter(from_member=self.member2, to_member=self.member1).first()
        keval_settle = Settlement.objects.filter(from_member=self.member3, to_member=self.member1).first()
        
        self.assertIsNotNone(paraj_settle)
        self.assertEqual(paraj_settle.amount, 500.00)
        
        self.assertIsNotNone(keval_settle)
        self.assertEqual(keval_settle.amount, 500.00)
