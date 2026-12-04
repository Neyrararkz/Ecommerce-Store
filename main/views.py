from django.shortcuts import render, get_object_or_404, redirect
from .models import Category, Product, Review
from order.models import Order, OrderItem
from django.views.generic import TemplateView, ListView
from django.db.models import Q  
from django.views.decorators.http import require_POST
from decimal import Decimal 
from django.contrib.auth.forms import UserCreationForm
from .forms import ReviewForm
from django.core.paginator import Paginator
from django.db.models import Count, Sum, Avg, Min, Max, F
from django.contrib.admin.views.decorators import staff_member_required
from django.shortcuts import render

@staff_member_required
def statistics(request):
 # Здесь создайте stats, sales, categories, statuses и popular.
 # Не забудьте определить DONE и sold перед их использованием.
 
    stats = Product.objects.aggregate(
        total=Count("id"),
        average=Avg("price"),
        cheapest=Min("price"),
        highest=Max("price")
    )
    print(stats)

    DONE = "completed"
    sold = OrderItem.objects.filter(order__status=DONE)
    sales = sold.aggregate(
    total=Sum(F("price") * F("quantity"), default=0)
    )
    print(sales["total"])

    categories = Category.objects.annotate(
        product_count=Count("categories"),
        average_price=Avg("categories__price"),
        min_price=Min("categories__price"),
        max_price=Max("categories__price")
    ).order_by("-product_count")
    for category in categories:
        print(category.name, category.product_count,
            category.average_price,
            category.min_price,
            category.max_price
        )

    statuses = (
    Order.objects.values("status")
        .annotate(total=Count("id"))
        .order_by("-total")
    )
    print(list(statuses))
    print(statuses.query)

    popular = sold[:5]
    print(popular)

    names = (
    Order.objects.values("id", "user_name")
        .annotate(total_sold=Sum("items__quantity"))
        .order_by("total_sold", "id")[:5]
    )
    print(list(names))

    context = {
    "stats": stats,
    "sales": sales,
    "categories": categories,
    "statuses": statuses,
    "popular": popular,
    "product_count": Product.objects.count(),
    "order_count": Order.objects.count(),
    "category_count": Category.objects.count(),
    "more_than_50000": Product.objects.filter(price__gt=50000).count(),
    "orders": Order.objects.all()
    }
    return render(request, "main/statistics.html", context)

class TestTemplateView(TemplateView):
    template_name = "main/test.html"

class ProductListView(ListView):
    model = Product
    template_name = "main/index.html"
    context_object_name = "products"
    extra_context = {"title": "Главная страница"}

    def get_queryset(self):
        self.category = self.request.GET.get("category", "all")
        self.searchText = self.request.GET.get("text", "").strip()
        products = Product.objects.filter(available=True)
        if (self.category != "all"):
            products = products.filter(category__slug=self.category)
        if (self.searchText != ""):
            products = products.filter(
                Q(name__icontains=self.searchText) | 
                Q(description__icontains=self.searchText) |
                Q(category__name__icontains=self.searchText)
                )
        self.sort_price = self.request.GET.get("sort_price", "")
        self.sort_name = self.request.GET.get("sort_name", "")
        ordering = {
            "price_asc": "price",
            "price_desc": "-price",
            "name_asc": "name",
            "name_desc": "-name"
        }
        selected_option_price = ordering.get(self.sort_price, "id")    
        selected_option_name = ordering.get(self.sort_name, "id")
        if selected_option_price != "id" or selected_option_name != "id":
            if selected_option_price != "id" and selected_option_name != "id":
                products = products.order_by(selected_option_price, selected_option_name, "id")
            elif selected_option_price != "id" and selected_option_name == "id":
                products = products.order_by(selected_option_price, "id")
            elif selected_option_price == "id" and selected_option_name != "id":
                products = products.order_by(selected_option_name, "id")
        else:
            products = products.order_by("id")      

        self.per_page = self.request.GET.get("per_page", "6")

        self.products_paginator = Paginator(products, self.per_page)
        self.page_number = self.request.GET.get("page", "")
        self.page = self.products_paginator.get_page(self.page_number)

        self.start_index = self.page.start_index
        self.end_index = self.page.end_index
        self.count = self.products_paginator.count
        return products

    def get_context_data(self, **kwargs):
        

        context = super().get_context_data(**kwargs)
        context["title"] = "Главная страница"
        context["categories"] = Category.objects.all()
        context["category_select"] = self.category
        context["search_text"] = self.searchText
        context["reviews"] = Review.objects.all()
        context["sort_price_selected"] = self.sort_price
        context["sort_name_selected"] = self.sort_name
        context["per_page_selected"] = self.per_page
        context["products_paginator"] = self.products_paginator
        context["page_number"] = self.page_number
        context["page"] = self.page
        context["start_index"] = self.start_index
        context["end_index"] = self.end_index
        context["count"] = self.count

        params = self.request.GET.copy()
        params.pop("page", None) 
        params = params.urlencode()
        context["params"] = params

        return context
        

def product_detail(request, pk, slug):
    product = get_object_or_404(Product, pk=pk, slug=slug)
    reviews = Review.objects.filter(product=product)
    error = ''

    if request.method == "POST":
        form = ReviewForm(request.POST)
        if form.is_valid():
            review = form.save(commit=False)
            review.product = product
            form.save()
        else:
            error = "Некорректная форма"
    else:
        form = ReviewForm()

    context = {
        "product": product,
        "reviews": reviews,
        "form": form,
        "error": error
    }
    return render(request, "main/product_detail.html", context)

@require_POST
def add_cart(request, product_id):
    cart = request.session.get("cart", {})
    product_id = str(product_id)

    if product_id in cart:
        cart[product_id] += 1
    else:
        cart[product_id] = 1

    request.session["cart"] = cart
    return redirect('cart_detail')

def minus_cart(request, product_id):
    cart = request.session.get("cart", {})
    product_id = str(product_id)

    if cart[product_id] > 1:
        cart[product_id] -= 1
    

    request.session["cart"] = cart
    return redirect('cart_detail')

def remove_cart(request, product_id):
    cart = request.session.get("cart", {})
    product_id = str(product_id)
    cart.pop(str(product_id))
    request.session["cart"] = cart
    return redirect('cart_detail')
    
def detail_cart(request):
    cart = request.session.get("cart", {})

    products = Product.objects.filter(id__in=cart.keys())

    items = []
    total_price = Decimal("0.00")
    total_quantity = 0

    for product in products:
        quantity = cart[str(product.id)]
        item_total = product.price * quantity

        items.append({
            "product": product,
            "quantity": quantity,
            "item_total": item_total
        })
        total_price += item_total
        total_quantity += quantity

    context = {
        "total_price": total_price,
        "total_quantity": total_quantity,
        "items": items
    }

    return render(request, 'main/cart_detail.html', context)


def register(request):
    if request.method == "POST":
        form = UserCreationForm(request.POST)
        if form.is_valid():
            form.save()
            return redirect('login')
    else:
        form = UserCreationForm()

    context = {
        "form": form
    }
    return render(request, 'main/register.html', context)

def accounts_profile(request):
    context = {
        "user": request.user
    }
    return render(request, 'main/account_profile.html', context)



@require_POST
def add_comparison(request, product_id):
    comparison = request.session.get("comparison", [])

    if product_id in comparison:
        return redirect('main')
    elif len(comparison) == 2:
        return redirect('main')
    else:
        comparison.append(product_id)

    request.session["comparison"] = comparison
    return redirect('main')

def comparison(request):
    comparison = request.session.get("comparison", [])
    products = Product.objects.filter(id__in=comparison)
    
    context = {
        "products": products,
        "len": len(comparison)
    }
    return render(request, 'main/comparison.html', context)

@require_POST
def remove_comparison(request, product_id):
    comparison = request.session.get("comparison", [])
    
    if product_id in comparison:
        comparison.remove(product_id)
        request.session["comparison"] = comparison

    return redirect('comparison')



