from rest_framework.decorators import api_view, permission_classes
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response
from rest_framework import status

from .models import InventoryItem
from .serializers import InventoryItemSerializer

from drf_spectacular.utils import extend_schema
from django.shortcuts import render
from .permissions import RoleAccess


def inventory_form(request):
    return render(request, "inventory/inventory.html")

@api_view(['GET'])
def health(request):
    return Response({"status": "healthy"})


@api_view(['GET'])
def ping(request):
    return Response({"ping": "pong"})


@api_view(['GET'])
def version(request):
    return Response({"version": "0.0.1"})


@extend_schema(request=InventoryItemSerializer, methods=['POST'])
@api_view(['GET','POST'])
@permission_classes([IsAuthenticated, RoleAccess])
def inventory(request):
    if request.method == 'GET':
        items = InventoryItem.objects.all()
        serializer = InventoryItemSerializer(items, many=True)
        return Response(serializer.data)
    
    if request.method == 'POST':
        serializer = InventoryItemSerializer(data=request.data)
        if serializer.is_valid():
            serializer.save()
            return Response(serializer.data, status=status.HTTP_201_CREATED)
        return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)
    