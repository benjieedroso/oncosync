import base64
import io
import json

import qrcode
import qrcode.image.svg
from django.contrib.auth.decorators import login_required, user_passes_test
from django.contrib.auth.models import User
from django.db import transaction
from django.http import HttpResponseBadRequest
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse
from django.views.decorators.http import require_POST

from .forms import CaseForm, CaseTypeForm, MarkerForm, PlanFormSet, UserCreateForm
from .models import Case, Marker, Notification, create_notification


def superuser_required(view_func):
    """Restrict a view to superusers only."""
    return user_passes_test(lambda u: u.is_superuser, login_url='login')(view_func)

# Image key -> static file path and label
IMAGE_CONFIG = {
    'breast_front': {'label': 'Front View', 'file': 'cases/images/defaults/breast_front.jpg', 'type': 'breast'},
    'breast_left':  {'label': 'Left View',  'file': 'cases/images/defaults/breast_left.jpg',  'type': 'breast'},
    'breast_right': {'label': 'Right View', 'file': 'cases/images/defaults/breast_right.jpg', 'type': 'breast'},
    'thyroid_1':    {'label': 'Thyroid View 1', 'file': 'cases/images/defaults/thyroid_1.jpg', 'type': 'thyroid'},
    'thyroid_2':    {'label': 'Thyroid View 2', 'file': 'cases/images/defaults/thyroid_2.jpg', 'type': 'thyroid'},
}

PLAN_LETTERS = 'ABCDEFGHIJKLMNOPQRSTUVWXYZ'


def plan_label_for_index(i):
    # A-Z, then AA, AB...
    if i < 26:
        return f"Plan {PLAN_LETTERS[i]}"
    return f"Plan {PLAN_LETTERS[i // 26 - 1]}{PLAN_LETTERS[i % 26]}"


def images_for_case(case):
    return {k: v for k, v in IMAGE_CONFIG.items() if v['type'] == case.case_type}


def _qr_data_uri(url):
    # Pure-Python SVG factory: works without Pillow / native image libraries.
    img = qrcode.make(url, image_factory=qrcode.image.svg.SvgPathImage)
    buf = io.BytesIO()
    img.save(buf)
    b64 = base64.b64encode(buf.getvalue()).decode('ascii')
    return f"data:image/svg+xml;base64,{b64}"


def _sync_plan_labels(case):
    """Ensure plans have sequential Plan A/B/C labels based on order."""
    plans = list(case.plans.order_by('order', 'id'))
    for i, plan in enumerate(plans):
        desired = plan_label_for_index(i)
        if plan.label != desired or plan.order != i:
            plan.label = desired
            plan.order = i
            plan.save(update_fields=['label', 'order'])


@login_required
def case_list(request):
    q = request.GET.get('q', '').strip()
    case_type = request.GET.get('type', '').strip()
    cases = Case.objects.all()
    if q:
        from django.db.models import Q
        cases = cases.filter(Q(mrn__icontains=q) | Q(patient_name__icontains=q))
    if case_type in ('breast', 'thyroid'):
        cases = cases.filter(case_type=case_type)
    return render(request, 'cases/case_list.html', {
        'cases': cases,
        'q': q,
        'type_filter': case_type,
    })


@login_required
def case_create(request):
    if request.method == 'POST':
        form = CaseForm(request.POST)
        formset = PlanFormSet(request.POST, prefix='plans')
        if form.is_valid() and formset.is_valid():
            with transaction.atomic():
                case = form.save(commit=False)
                case.created_by = request.user
                case.case_type = ''  # selected in step 2
                case.save()
                formset.instance = case
                # save only non-empty plans
                plans = formset.save(commit=False)
                saved_index = 0
                for plan in plans:
                    if not (plan.title.strip() or plan.details.strip()):
                        continue
                    plan.order = saved_index
                    plan.label = plan_label_for_index(saved_index)
                    plan.save()
                    saved_index += 1
                for obj in formset.deleted_objects:
                    # only delete if it existed
                    if obj.pk:
                        obj.delete()
                _sync_plan_labels(case)
            create_notification(request.user, 'Step 1 saved. Select the case type.', 'success')
            return redirect('case_select_type', pk=case.pk)
    else:
        form = CaseForm()
        formset = PlanFormSet(prefix='plans')
    return render(request, 'cases/case_form.html', {
        'form': form,
        'formset': formset,
        'title': 'New Case',
        'submit_label': 'Next: Select Case Type',
        'step': 1,
    })


@login_required
def case_edit(request, pk):
    case = get_object_or_404(Case, pk=pk)
    if request.method == 'POST':
        form = CaseForm(request.POST, instance=case)
        formset = PlanFormSet(request.POST, instance=case, prefix='plans')
        if form.is_valid() and formset.is_valid():
            with transaction.atomic():
                form.save()
                plans = formset.save(commit=False)
                for plan in plans:
                    # if empty and not an existing meaningful record, skip creating
                    if not plan.pk and not (plan.title.strip() or plan.details.strip()):
                        continue
                    # if existing was cleared, delete it
                    if plan.pk and not (plan.title.strip() or plan.details.strip()):
                        plan.delete()
                        continue
                    plan.save()
                for obj in formset.deleted_objects:
                    if obj.pk:
                        obj.delete()
                _sync_plan_labels(case)
            create_notification(request.user, 'Case details updated.', 'success')
            if not case.case_type:
                return redirect('case_select_type', pk=case.pk)
            return redirect('case_markers', pk=case.pk)
    else:
        form = CaseForm(instance=case)
        formset = PlanFormSet(instance=case, prefix='plans')
    return render(request, 'cases/case_form.html', {
        'form': form,
        'formset': formset,
        'case': case,
        'title': f'Edit Case - {case.patient_name}',
        'submit_label': 'Save & Continue',
        'step': 1,
    })


@login_required
def case_select_type(request, pk):
    case = get_object_or_404(Case, pk=pk)
    if request.method == 'POST':
        form = CaseTypeForm(request.POST, instance=case)
        if form.is_valid():
            old_type = case.case_type
            case = form.save()
            # if type changed, remove markers that don't belong to the new type
            if old_type and old_type != case.case_type:
                allowed = set(images_for_case(case).keys())
                case.markers.exclude(image_key__in=allowed).delete()
            create_notification(request.user, f'Step 2 saved. {case.get_case_type_display()} selected.', 'success')
            return redirect('case_markers', pk=case.pk)
    else:
        form = CaseTypeForm(instance=case)
    return render(request, 'cases/case_select_type.html', {
        'case': case,
        'form': form,
    })


@login_required
def case_markers(request, pk):
    """Step 3: add markers. Saved as they are added. Markers are optional."""
    case = get_object_or_404(Case.objects.prefetch_related('plans', 'markers'), pk=pk)
    if not case.case_type:
        create_notification(request.user, 'Please select a case type to continue.', 'info')
        return redirect('case_select_type', pk=case.pk)

    image_items = images_for_case(case)
    markers_by_image = {}
    for m in case.markers.all():
        markers_by_image.setdefault(m.image_key, []).append(m)
    markers_json = json.dumps([
        {
            'id': m.id,
            'image_key': m.image_key,
            'x_percent': m.x_percent,
            'y_percent': m.y_percent,
            'name': m.name,
            'size': m.size,
            'details': m.details,
            'grade': m.grade,
        } for m in case.markers.all()
    ])
    has_markers = case.markers.exists()
    marker_form = MarkerForm()
    return render(request, 'cases/case_markers.html', {
        'case': case,
        'image_items': image_items,
        'markers_by_image': markers_by_image,
        'markers_json': markers_json,
        'marker_form': marker_form,
        'has_markers': has_markers,
    })


@login_required
def case_detail(request, pk):
    """Review/overview. Markers are optional."""
    case = get_object_or_404(Case.objects.prefetch_related('plans', 'markers'), pk=pk)
    if not case.case_type:
        create_notification(request.user, 'Please select a case type to continue.', 'info')
        return redirect('case_select_type', pk=case.pk)

    image_items = images_for_case(case)
    markers_by_image = {}
    for m in case.markers.all():
        markers_by_image.setdefault(m.image_key, []).append(m)
    markers_json = json.dumps([
        {
            'id': m.id,
            'image_key': m.image_key,
            'x_percent': m.x_percent,
            'y_percent': m.y_percent,
            'name': m.name,
            'size': m.size,
            'details': m.details,
            'grade': m.grade,
        } for m in case.markers.all()
    ])
    share_url = request.build_absolute_uri(reverse('case_share', kwargs={'token': case.share_token}))
    qr_data_uri = _qr_data_uri(share_url)
    return render(request, 'cases/case_detail.html', {
        'case': case,
        'image_items': image_items,
        'markers_by_image': markers_by_image,
        'markers_json': markers_json,
        'share_url': share_url,
        'qr_data_uri': qr_data_uri,
        'has_markers': case.markers.exists(),
    })


@login_required
@require_POST
def case_delete(request, pk):
    case = get_object_or_404(Case, pk=pk)
    name = case.patient_name
    case.delete()
    create_notification(request.user, f'Case for {name} deleted.', 'success')
    return redirect('case_list')


@login_required
@superuser_required
def user_management(request):
    """User management: list accounts and create new ones (superuser only)."""
    users = User.objects.all().order_by('username')
    if request.method == 'POST':
        form = UserCreateForm(request.POST)
        if form.is_valid():
            form.save()
            create_notification(request.user, f'Account for "{form.cleaned_data["username"]}" created.', 'success')
            return redirect('user_management')
    else:
        form = UserCreateForm()
    return render(request, 'cases/user_management.html', {
        'users': users,
        'form': form,
    })


@login_required
@superuser_required
@require_POST
def user_delete(request, pk):
    """Delete a user account after confirming by typing the username;
    all of their cases are deleted too (created_by uses PROTECT)."""
    target = get_object_or_404(User, pk=pk)

    if target == request.user:
        create_notification(request.user, 'You cannot delete your own account.', 'danger')
        return redirect('user_management')
    if target.is_superuser:
        create_notification(request.user, 'Cannot delete a superuser account.', 'danger')
        return redirect('user_management')

    case_count = Case.objects.filter(created_by=target).count()
    confirm = request.POST.get('confirm_username', '').strip()

    if confirm != target.username:
        create_notification(request.user, f'Username did not match "{target.username}". Account not deleted.', 'danger')
        return redirect('user_management')

    # Delete the user's cases first (FK is PROTECTED), then the user.
    Case.objects.filter(created_by=target).delete()
    target.delete()
    create_notification(
        request.user,
        f'Account for "{target.username}" and {case_count} case(s) deleted.',
        'success',
    )
    return redirect('user_management')


@login_required
@require_POST
def notification_mark_read(request, pk):
    notif = get_object_or_404(Notification, pk=pk, user=request.user)
    notif.is_read = True
    notif.save(update_fields=['is_read'])
    return redirect(request.META.get('HTTP_REFERER', 'case_list'))


@login_required
@require_POST
def notification_mark_all_read(request):
    Notification.objects.filter(user=request.user, is_read=False).update(is_read=True)
    return redirect(request.META.get('HTTP_REFERER', 'case_list'))


@login_required
@require_POST
def notification_delete(request, pk):
    notif = get_object_or_404(Notification, pk=pk, user=request.user)
    notif.delete()
    return redirect(request.META.get('HTTP_REFERER', 'case_list'))


@login_required
@require_POST
def marker_add(request, pk):
    case = get_object_or_404(Case, pk=pk)
    if not case.case_type:
        return HttpResponseBadRequest('Select a case type first.')
    form = MarkerForm(request.POST)
    if not form.is_valid():
        return render(request, 'cases/partials/marker_form_errors.html', {'form': form}, status=400)
    marker = form.save(commit=False)
    allowed = images_for_case(case).keys()
    if marker.image_key not in allowed:
        return HttpResponseBadRequest('Invalid image for this case type.')
    marker.case = case
    marker.save()
    markers = case.markers.filter(image_key=marker.image_key)
    response = render(request, 'cases/partials/marker_list.html', {
        'case': case,
        'image_key': marker.image_key,
        'markers': markers,
        'saved_marker_id': marker.id,
    })
    response['HX-Trigger'] = json.dumps({
        'markersChanged': {'count': case.markers.count()},
        'showToast': {'level': 'success', 'message': 'Marker saved.'},
    })
    create_notification(request.user, 'Marker saved.', 'success')
    return response


@login_required
@require_POST
def marker_delete(request, pk, marker_id):
    case = get_object_or_404(Case, pk=pk)
    marker = get_object_or_404(Marker, pk=marker_id, case=case)
    image_key = marker.image_key
    marker.delete()
    markers = case.markers.filter(image_key=image_key)
    response = render(request, 'cases/partials/marker_list.html', {
        'case': case,
        'image_key': image_key,
        'markers': markers,
    })
    response['HX-Trigger'] = json.dumps({
        'markersChanged': {'count': case.markers.count()},
        'showToast': {'level': 'info', 'message': 'Marker removed.'},
    })
    create_notification(request.user, 'Marker removed.', 'info')
    return response


@login_required
def marker_list_partial(request, pk, image_key):
    case = get_object_or_404(Case, pk=pk)
    if not case.case_type or image_key not in images_for_case(case):
        return HttpResponseBadRequest('Invalid image.')
    markers = case.markers.filter(image_key=image_key)
    return render(request, 'cases/partials/marker_list.html', {
        'case': case,
        'image_key': image_key,
        'markers': markers,
    })


def case_share(request, token):
    """Public read-only view via share token (no login required)."""
    case = get_object_or_404(Case.objects.prefetch_related('plans', 'markers'), share_token=token)
    image_items = images_for_case(case) if case.case_type else {}
    markers_by_image = {}
    for m in case.markers.all():
        markers_by_image.setdefault(m.image_key, []).append(m)
    markers_json = json.dumps([
        {
            'id': m.id,
            'image_key': m.image_key,
            'x_percent': m.x_percent,
            'y_percent': m.y_percent,
            'name': m.name,
            'size': m.size,
            'details': m.details,
            'grade': m.grade,
        } for m in case.markers.all()
    ])
    share_url = request.build_absolute_uri(reverse('case_share', kwargs={'token': case.share_token}))
    qr_data_uri = _qr_data_uri(share_url)
    return render(request, 'cases/case_share.html', {
        'case': case,
        'image_items': image_items,
        'markers_by_image': markers_by_image,
        'markers_json': markers_json,
        'share_url': share_url,
        'qr_data_uri': qr_data_uri,
        'public': True,
    })


@login_required
def case_print(request, pk):
    case = get_object_or_404(Case.objects.prefetch_related('plans', 'markers'), pk=pk)
    if not case.case_type:
        return redirect('case_select_type', pk=case.pk)
    image_items = images_for_case(case)
    markers_by_image = {}
    for m in case.markers.all():
        markers_by_image.setdefault(m.image_key, []).append(m)
    markers_json = json.dumps([
        {
            'id': m.id,
            'image_key': m.image_key,
            'x_percent': m.x_percent,
            'y_percent': m.y_percent,
            'name': m.name,
            'size': m.size,
            'details': m.details,
            'grade': m.grade,
        } for m in case.markers.all()
    ])
    share_url = request.build_absolute_uri(reverse('case_share', kwargs={'token': case.share_token}))
    qr_data_uri = _qr_data_uri(share_url)
    return render(request, 'cases/case_print.html', {
        'case': case,
        'image_items': image_items,
        'markers_by_image': markers_by_image,
        'markers_json': markers_json,
        'share_url': share_url,
        'qr_data_uri': qr_data_uri,
    })
