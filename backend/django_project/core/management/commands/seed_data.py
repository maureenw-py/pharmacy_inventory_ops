import random
from datetime import date, datetime, time, timedelta
from decimal import Decimal

from django.contrib.auth import get_user_model
from django.core.management.base import BaseCommand
from django.db import transaction
from django.db.models import F, Sum
from django.db.models.functions import Coalesce
from django.utils import timezone

from inventory.models import Batch, Product
from sales.models import Sale, SaleItem

CASHIERS = ["Haneefah", "JJ", "Princess", "Favour"]

PHARMA_PRODUCTS = [
    ("Paracetamol", "500mg", "350.00", Product.Category.OTC),
    ("Ibuprofen", "400mg", "600.00", Product.Category.OTC),
    ("Amoxicillin", "500mg", "1800.00", Product.Category.PRESCRIPTION),
    ("Metronidazole", "400mg", "700.00", Product.Category.PRESCRIPTION),
    ("Ciprofloxacin", "500mg", "1500.00", Product.Category.PRESCRIPTION),
    ("Artemether Lumefantrine", "80/480mg", "2500.00", Product.Category.PRESCRIPTION),
    ("Loratadine", "10mg", "900.00", Product.Category.OTC),
    ("Cetirizine", "10mg", "800.00", Product.Category.OTC),
    ("Omeprazole", "20mg", "1200.00", Product.Category.OTC),
    ("Vitamin C", "1000mg", "1500.00", Product.Category.VITAMINS),
    ("Multivitamin", "", "3500.00", Product.Category.VITAMINS),
    ("Amlodipine", "5mg", "1400.00", Product.Category.PRESCRIPTION),
    ("Metformin", "500mg", "1000.00", Product.Category.PRESCRIPTION),
    ("Azithromycin", "500mg", "2800.00", Product.Category.PRESCRIPTION),
    ("Diclofenac", "50mg", "800.00", Product.Category.OTC),
    ("Oral Rehydration Salts", "", "250.00", Product.Category.OTC),
    ("Zinc Sulphate", "20mg", "1100.00", Product.Category.VITAMINS),
    ("Cough Syrup", "100ml", "1800.00", Product.Category.OTC),
    ("Ferrous Sulphate", "200mg", "600.00", Product.Category.VITAMINS),
    ("Hydrocortisone Cream", "15g", "1700.00", Product.Category.OTC),
]

GROCERY_PRODUCTS = [
    ("Whole Milk", "1l", "1800.00", True, Product.Category.FOOD_BEVERAGES),
    ("Plain Yoghurt", "500ml", "1500.00", True, Product.Category.FOOD_BEVERAGES),
    ("Sliced Bread", "600g", "1400.00", True, Product.Category.FOOD_BEVERAGES),
    ("Eggs", "30pcs", "4500.00", True, Product.Category.FOOD_BEVERAGES),
    ("Cheddar Cheese", "200g", "3200.00", True, Product.Category.FOOD_BEVERAGES),
    ("Butter", "250g", "3000.00", True, Product.Category.FOOD_BEVERAGES),
    ("Orange Juice", "1l", "2200.00", True, Product.Category.FOOD_BEVERAGES),
    ("Fresh Cream", "250ml", "2000.00", True, Product.Category.FOOD_BEVERAGES),
    ("Fruit Yoghurt", "150ml", "700.00", True, Product.Category.FOOD_BEVERAGES),
    ("Biscuits", "100g", "500.00", True, Product.Category.FOOD_BEVERAGES),
    ("Bar Soap", "150g", "700.00", False, Product.Category.PERSONAL_CARE),
    ("Toothpaste", "100ml", "1300.00", False, Product.Category.PERSONAL_CARE),
    ("Tissue Paper", "4pcs", "1500.00", False, Product.Category.HOUSEHOLD),
    ("Detergent", "500g", "1600.00", False, Product.Category.HOUSEHOLD),
    ("Body Lotion", "400ml", "3500.00", False, Product.Category.PERSONAL_CARE),
    ("Sanitary Pads", "10pcs", "1200.00", False, Product.Category.PERSONAL_CARE),
    ("Toothbrush", "", "600.00", False, Product.Category.PERSONAL_CARE),
    ("Hand Sanitizer", "250ml", "1800.00", False, Product.Category.PERSONAL_CARE),
    ("Shampoo", "250ml", "2500.00", False, Product.Category.PERSONAL_CARE),
    ("Drinking Water", "75cl", "300.00", False, Product.Category.FOOD_BEVERAGES),
]

WEEKDAY_FACTORS = [0.9, 0.85, 0.9, 0.95, 1.05, 1.2, 1.1]
OPEN_MIN = 8 * 60
CLOSE_MIN = 20 * 60
DAYS = 90


class Command(BaseCommand):
    help = "Seed the database with realistic fake products, batches and sales."

    def add_arguments(self, parser):
        parser.add_argument("--seed", type=int, default=None)
        parser.add_argument("--wipe-only", action="store_true")

    def handle(self, *args, **options):
        rng = random.Random(options["seed"])
        today = timezone.localdate()
        now = timezone.localtime()

        if options["wipe_only"]:
            with transaction.atomic():
                self.wipe()
            self.stdout.write(self.style.SUCCESS("Data wiped."))
            return

        with transaction.atomic():
            self.wipe()
            cashiers = self.ensure_cashiers()
            products = self.create_products(rng)

            weights = {p.pk: rng.randint(1, 6) for p in products}
            plan = self.plan_sales(rng, products, weights, cashiers, today, now)

            for idx in rng.sample(range(len(plan)), 3):
                plan[idx]["void"] = True

            pharma = [p for p in products if p.is_pharma]
            grocery_tracked = [p for p in products if not p.is_pharma and p.tracks_expiry]
            expired_products = rng.sample(pharma, 2)
            soon_products = rng.sample(
                [p for p in pharma if p not in expired_products], 3
            ) + rng.sample(grocery_tracked, 2)
            excluded = set(expired_products) | set(soon_products)
            low_products = rng.sample([p for p in products if p not in excluded], 6)
            low_ids = {p.pk for p in low_products}


            demand = {p.pk: [] for p in products}
            for s in plan:
                if s["void"]:
                    continue
                for p, q in s["items"]:
                    demand[p.pk].append((s["day"], q))

            batches = {}
            for p in products:
                if p.pk in low_ids:
                    leftover = rng.randint(1, p.reorder_threshold)
                else:
                    leftover = p.reorder_threshold + rng.randint(5, p.reorder_threshold * 3)
                batches[p.pk] = self.create_regular_batches(
                    rng, p, demand[p.pk], leftover, today
                )
            remaining = {b.pk: b.current_qty for lst in batches.values() for b in lst}

            for p in expired_products:
                expiry = today - timedelta(days=rng.randint(3, 25))
                received = expiry - timedelta(days=rng.randint(180, 365))
                self.create_extra_batch(rng, p, "EXP", received, expiry)

            for p in soon_products:
                expiry = today + timedelta(days=rng.randint(2, p.expiry_threshold - 1))
                received = today - timedelta(days=rng.randint(20, 80))
                self.create_extra_batch(rng, p, "SOON", received, expiry)

            sale_count = 0
            item_count = 0
            for s in plan:
                allocations = []
                for p, qty in s["items"]:
                    need = qty
                    eligible = sorted(
                        (
                            b
                            for b in batches[p.pk]
                            if b.received_date <= s["day"] and remaining[b.pk] > 0
                        ),
                        key=lambda b: (b.expiry_date or date.max, b.received_date),
                    )
                    for b in eligible:
                        if need == 0:
                            break
                        take = min(need, remaining[b.pk])
                        if not s["void"]:
                            remaining[b.pk] -= take
                        need -= take
                        allocations.append((p, b, take))

                if not allocations:
                    continue

                sale = Sale.objects.create(
                    sold_by=s["cashier"],
                    datetime_sold=s["sold_at"],
                    is_void=s["void"],
                    )

                if s["void"] == False:
                   sale_count += 1
                

                for p, b, take in allocations:
                    SaleItem.objects.create(
                        sale=sale,
                        batch=b,
                        product_name=p.full_name,
                        unit_price=p.price,
                        unit_cost=(b.total_cost / b.initial_qty).quantize(Decimal("0.01")),
                        qty_sold=take,
                    )

                    if s["void"]:
                        Batch.objects.filter(pk=b.pk).update(current_qty=F("current_qty") + take)
                    else:
                        item_count += 1
        low_count = (
            Product.objects.annotate(stock=Coalesce(Sum("batches__current_qty"), 0))
            .filter(stock__lte=F("reorder_threshold"))
            .count()
        )
        soon_count = sum(
            1
            for b in Batch.objects.select_related("product")
            if b.current_qty and b.expiry_date and b.expiry_date > today and b.expiring_soon
        )
        expired_count = Batch.objects.filter(expiry_date__lt=today).count()

        self.stdout.write(self.style.SUCCESS("Seeding complete."))
        self.stdout.write(f"Products: {Product.objects.count()}")
        self.stdout.write(f"Batches: {Batch.objects.count()}")
        self.stdout.write(f"Sales: {sale_count} ({Sale.objects.filter(is_void=True).count()} void)")
        self.stdout.write(f"Sale items: {item_count}")
        self.stdout.write(f"Low stock products: {low_count}")
        self.stdout.write(f"Expiring soon batches: {soon_count}")
        self.stdout.write(f"Expired batches: {expired_count}")

    def wipe(self):
        SaleItem.objects.all().delete()
        Sale.objects.all().delete()
        Batch.objects.all().delete()
        Product.objects.all().delete()

    def ensure_cashiers(self):
        User = get_user_model()
        cashiers = []
        for name in CASHIERS:
            email = name.lower() + "@gmail.com"
            user = User.objects.filter(email=email).first()
            if user is None:
                user = User.objects.create_user(email=email, name=name, password="!SeedPass123")
            cashiers.append(user)
        return cashiers

    def create_products(self, rng):
        products = []
        for name, strength, price, category in PHARMA_PRODUCTS:
            products.append(
                Product.objects.create(
                    name=name,
                    strength=strength,
                    price=Decimal(price),
                    category=category,
                    reorder_threshold=rng.randint(10, 30),
                    is_pharma=True,
                    tracks_expiry=True,
                )
            )
        for name, strength, price, tracks, category in GROCERY_PRODUCTS:
            products.append(
                Product.objects.create(
                    name=name,
                    strength=strength,
                    price=Decimal(price),
                    category=category,
                    reorder_threshold=rng.randint(10, 40),
                    is_pharma=False,
                    tracks_expiry=tracks,
                )
            )
        return products
    
    def pick_products(self, rng, products, weights, k):
        pool = list(products)
        w = [weights[p.pk] for p in pool]
        chosen = []
        for _ in range(k):
            i = rng.choices(range(len(pool)), weights=w)[0]
            chosen.append(pool.pop(i))
            w.pop(i)
        return chosen

    def plan_sales(self, rng, products, weights, cashiers, today, now):
        tz = timezone.get_current_timezone()
        plan = []
        for i in range(DAYS):
            day = today - timedelta(days=DAYS - 1 - i)
            end_min = CLOSE_MIN
            if day == today:
                end_min = min(CLOSE_MIN, now.hour * 60 + now.minute)
                if end_min <= OPEN_MIN:
                    continue

            trend = 12 + 12 * i / (DAYS - 1)
            count = trend * WEEKDAY_FACTORS[day.weekday()] * rng.uniform(0.9, 1.1)
            if day == today:
                count *= (end_min - OPEN_MIN) / (CLOSE_MIN - OPEN_MIN)
            count = max(1, round(count))

            minutes = sorted(
                int(rng.triangular(OPEN_MIN, end_min, min(1020, end_min)))
                for _ in range(count)
            )
            for m in minutes:
                sold_at = timezone.make_aware(
                    datetime.combine(day, time(m // 60, m % 60)), tz
                )
                k = rng.choices([1, 2, 3, 4], [50, 30, 15, 5])[0]
                chosen = self.pick_products(rng, products, weights, k)
                items = [
                    (p, rng.choices([1, 2, 3, 4, 5], [50, 25, 12, 8, 5])[0])
                    for p in chosen
                ]
                plan.append(
                    {
                        "day": day,
                        "sold_at": sold_at,
                        "cashier": rng.choice(cashiers),
                        "items": items,
                        "void": False,
                    }
                )
        return plan

    def unit_cost(self, rng, product):
        margin = Decimal(str(round(rng.uniform(0.55, 0.8), 2)))
        return (product.price * margin).quantize(Decimal("0.01"))

    def create_regular_batches(self, rng, product, demand, leftover, today):
        n = rng.randint(2, 4)
        days_ago = [90 + rng.randint(0, 7)]
        days_ago += sorted(rng.sample(range(8, 82), n - 1), reverse=True)
        dates = [today - timedelta(days=d) for d in days_ago]

        kept = []
        for i, received in enumerate(dates):
            upper = dates[i + 1] if i + 1 < len(dates) else None
            qty = sum(
                q for d, q in demand if d >= received and (upper is None or d < upper)
            )
            if upper is None:
                qty += leftover
            if qty > 0:
                kept.append((received, qty))

        if product.tracks_expiry:
            if product.is_pharma:
                offsets = sorted(rng.randint(120, 420) for _ in kept)
            else:
                offsets = sorted(rng.randint(20, 60) for _ in kept)
        else:
            offsets = [None] * len(kept)

        created = []
        for (received, qty), offset in zip(kept, offsets):
            unit_cost = self.unit_cost(rng, product)
            created.append(
                Batch.objects.create(
                    product=product,
                    batch_code=f"{product.pk:03d}-{received:%y%m%d}",
                    initial_qty=qty,
                    total_cost=(unit_cost * qty).quantize(Decimal("0.01")),
                    received_date=received,
                    expiry_date=None if offset is None else today + timedelta(days=offset),
                )
            )
        return created

    def create_extra_batch(self, rng, product, tag, received, expiry):
        qty = rng.randint(15, 40)
        unit_cost = self.unit_cost(rng, product)
        return Batch.objects.create(
            product=product,
            batch_code=f"{tag}-{product.pk:03d}",
            initial_qty=qty,
            total_cost=(unit_cost * qty).quantize(Decimal("0.01")),
            received_date=received,
            expiry_date=expiry,
        )