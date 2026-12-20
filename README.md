## Pharmacy Inventory and Operations Platform

A full-stack web application for pharmacy inventory and operations management, built with Django REST Framework, PostgreSQL, and React.

### 🌟 Highlights

The full capabilities are listed in the _Features_ section, but for now here are the ones I'm most proud of:

- **Batch-level expiry tracking** that flags expired and soon-to-expire stock
- **Barcode scanning** for product input (using the webcam, not a scanner, for now)
- **Configurable reorder thresholds** per product
- **Data seeding command** that generates realistic inventory and sales data for development and demos with repeatable randomness
- **Role-based authentication** preventing staff from accessing manager-only routes (will be expanded upon in v2; more about that in the _Features Coming Soon_ section)

### ℹ️ Overview

> _This software is designed to be used internally by a small-to-medium-sized pharmacy for managing inventory._

The vast majority of pharmacies in Nigeria offer general grocery products as well as pharmaceuticals, so this platform was made to accommodate that.

After interviewing several local pharmacies about their software, I learned that **role-based authentication**, **revenue reporting**, **expiry tracking**, **barcode scanning** and **low-stock alerts** are what is most important to them. Most software they encountered had some, but not all, of these handled. **_This is my first attempt at filling that gap._**

## 🚀 Installation and Usage

### Prerequisites

- Python 3.10+, Node 22.23+, PostgreSQL 18.6+

### Backend

1. Clone the repo, then create and activate a virtual environment
2. `pip install -r requirements.txt`
3. Navigate to `settings.py` (`backend` > `django_project` > `app` > `settings.py`) and fill in `DB_NAME`, `DB_PASSWORD` and `SECRET_KEY`
4. `python manage.py migrate`
5. `python manage.py seed_data` or `python manage.py seed_data --seed 42` for repeatable randomness (optional, loads demo data)
6. `python manage.py runserver`

### Frontend

1. Enter the frontend folder
2. `npm install` (or your package manager)
3. Enter the env var for `VITE_BASE_URL`
4. `npm run dev`

### 🎨 Features (v1)

### 😊 User Interface

- **Web client** covering every feature below (auth, dashboard, inventory, profile)
- **Client-side routing / protected routes**: unauthenticated users are redirected to login
- **API integration**: token handling, error and loading states, etc.

#### 🔐 Authentication & Security

- **Two-step registration**: accounts stay pending until verified via a token-based flow
- **Email OTP verification**: one-time codes confirm email ownership (console backend in development, swappable for SMTP)
- **Stateless JWT authentication** for login and logout with token invalidation
- **Secure password reset** through emailed links
- **User enumeration mitigation**: responses don't reveal whether an account exists

#### 📊 Dashboard

- **Revenue aggregation** across daily, weekly, and monthly windows
- **Low-stock alerts** driven by per-product reorder thresholds
- **Expired and expiring-soon alerts**

#### 📦 Inventory

- **Product-to-batch data model**: each product exposes its batches, each with its own stock and expiry
- **Full CRUD** on products
- **Barcode scanning**
- **Search, filtering, sorting, and pagination** for large catalogs
- **Bulk CSV import/export** for data migration and reporting
- **Configurable reorder thresholds**

#### 👤 Profile

- **User-scoped profile endpoint** returning only the authenticated user's data

#### ⚙️ Utilities

- **Application logging** for debugging and auditing
- **Data seeding command**
- **Cleanup command** that purges unverified accounts older than 24 hours

### ⏳ Features Coming Soon (v2+)

#### 🛡️ Access Control & Administration

- **Role-based access control (RBAC) expansion**: role-specific routes and views for cashiers (sales), inventory staff, and pharmacists (combined permissions)
- **Permission-gated price management**: only managers can modify product prices
- **Managed user lifecycle**: managers can create staff and other managers and remove staff, with managers protected from deletion

#### 🔍 Auditing & Accountability

- **Staff activity audit trail**: records user actions so managers can review who did what
- **Stock reconciliation log**: records discrepancies between system and physical stock, with a reason for each adjustment, and is only accessible to the manager

#### 📋 Procurement & Reporting

- **Supplier price catalog**: stores supplier pricing to compare costs when reordering
- **Automated reorder dispatch via WhatsApp Business API**: sends reorder lists directly to suppliers on the channel most Nigerian pharmacies already use
- **Revenue and stock reports**: aggregated analytics for business insight

#### 📐 Platform & Architecture

- **Multi-tenancy**: multiple pharmacies share one deployment with strict data isolation per pharmacy
- **Progressive Web App (PWA)**: installable on mobile with an app-like experience
- **Responsive design** across screen sizes

### 🖼️ Gallery

Just a few screenshots of the main pages.

## Screenshots

![Register](images/reg.png)

_Pending user token issued after registration_

![Dashboard](images/dash.png)

_Revenue summary, low-stock alerts, and expiry tracking_

![Inventory](images/inv.png)

_Products with expandable batches, search, filtering, and pagination_

### ✍️ Author

> _Available for internships and freelance opportunities._

I'm Maureen Wowo, a computer engineering student based in Nigeria. I enjoy making and deploying full-stack products and tools in my spare time.

If you like, you can:

- Follow me on LinkedIn: [https://www.linkedin.com/in/maureen-wowo-95790b302/](https://www.linkedin.com/in/maureen-wowo-95790b302/)
- Read my weekly-_ish_ Hashnode blog: <https://maureencodes.hashnode.dev/>
- Check out my other repos: [https://github.com/maureenw-py?tab=repositories](https://github.com/maureenw-py?tab=repositories)
