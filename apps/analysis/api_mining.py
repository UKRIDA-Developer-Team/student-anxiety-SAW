import json
import os
from uuid import UUID

from django.core.files.base import ContentFile
from django.core.files.storage import default_storage
from django.shortcuts import get_object_or_404
from django.utils import timezone
from rest_framework import status
from rest_framework.permissions import IsAdminUser
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.analysis.models import MiningDataset, ParameterSPK
from apps.analysis.services import mining, preprocessing, parameters
from apps.analysis.services.parameters import DEFAULT_THRESHOLDS, EXPERT_WEIGHTS


def serialize_parameter(param):
    model_name = getattr(param, "model_name", None)
    model_report = getattr(param, "model_report", None) or {}
    is_legacy = (not model_report or model_name != "random_forest")
    dataset_summary = None
    if getattr(param, "dataset", None):
        ds = param.dataset
        dataset_summary = {
            "id": str(ds.id),
            "name": ds.name,
            "row_count": ds.row_count,
        }
    return {
        "id": str(param.id),
        "version": param.version,
        "created_at": param.created_at.isoformat() if param.created_at else None,
        "is_active": param.is_active,
        "n_samples": param.n_samples,
        "method": param.method,
        "alpha": param.alpha,
        "weights_data": param.weights_data or {},
        "weights_expert": param.weights_expert or {},
        "weights_final": param.weights_final or {},
        "thresholds": param.thresholds or {},
        "validation_metrics": param.validation_metrics or {},
        "warnings": param.warnings or [],
        "config": param.config or {},
        "model_name": model_name,
        "is_legacy": bool(is_legacy),
        "model_report": model_report if not is_legacy else {},
        "dataset": dataset_summary,
    }


class MiningDatasetListCreateView(APIView):
    permission_classes = [IsAdminUser]

    def get(self, request):
        datasets = MiningDataset.objects.all()[:100]
        results = []
        for ds in datasets:
            results.append({
                "id": str(ds.id),
                "name": ds.name,
                "original_filename": ds.original_filename,
                "size_bytes": ds.size_bytes,
                "row_count": ds.row_count,
                "columns": ds.columns or [],
                "status": ds.status,
                "profile": ds.profile or {},
                "created_at": ds.created_at.isoformat() if ds.created_at else None,
            })
        return Response({"count": len(results), "results": results})

    def post(self, request):
        file_obj = request.FILES.get("file")
        if not file_obj:
            return Response({"detail": "File tidak ditemukan."}, status=status.HTTP_400_BAD_REQUEST)
        name = request.data.get("name") or file_obj.name
        filename = file_obj.name.lower()
        if not filename.endswith(".csv"):
            return Response({"detail": "Hanya file .csv yang diperbolehkan."}, status=status.HTTP_400_BAD_REQUEST)
        # Check size (10 MB)
        if file_obj.size > 10 * 1024 * 1024:
            return Response({"detail": "Ukuran file terlalu besar (maks 10 MB)."}, status=status.HTTP_400_BAD_REQUEST)
        try:
            # Read and profile
            df = preprocessing.read_csv(file_obj)
            profile = preprocessing.profile_frame(df)
        except ValueError as e:
            if str(e) == "EMPTY_DATASET":
                return Response({"detail": "File CSV kosong."}, status=status.HTTP_400_BAD_REQUEST)
            return Response({"detail": "File CSV tidak valid."}, status=status.HTTP_400_BAD_REQUEST)
        except Exception:
            return Response({"detail": "Gagal membaca file CSV."}, status=status.HTTP_400_BAD_REQUEST)

        # Save file
        try:
            file_obj.seek(0)
            content = file_obj.read()
            # Generate unique name
            import uuid

            ext = os.path.splitext(file_obj.name)[1] or ".csv"
            unique_name = f"mining/datasets/{timezone.now().strftime('%Y/%m')}/{uuid.uuid4()}{ext}"
            saved_path = default_storage.save(unique_name, ContentFile(content))
        except Exception:
            return Response({"detail": "Gagal menyimpan file."}, status=status.HTTP_500_INTERNAL_SERVER_ERROR)

        try:
            ds = MiningDataset.objects.create(
                name=name,
                file=saved_path,
                original_filename=file_obj.name,
                size_bytes=file_obj.size,
                row_count=profile.get("row_count", 0),
                columns=profile.get("columns", []),
                profile=profile,
                preview=profile.get("preview", []),
                status=MiningDataset.Status.UPLOADED,
                uploaded_by=request.user,
            )
        except Exception:
            return Response({"detail": "Gagal menyimpan dataset."}, status=status.HTTP_500_INTERNAL_SERVER_ERROR)

        return Response({
            "id": str(ds.id),
            "name": ds.name,
            "original_filename": ds.original_filename,
            "size_bytes": ds.size_bytes,
            "row_count": ds.row_count,
            "columns": ds.columns or [],
            "status": ds.status,
            "profile": ds.profile or {},
            "preview": ds.preview or [],
            "created_at": ds.created_at.isoformat() if ds.created_at else None,
        }, status=status.HTTP_201_CREATED)


class MiningDatasetDetailView(APIView):
    permission_classes = [IsAdminUser]

    def get(self, request, dataset_id):
        ds = get_object_or_404(MiningDataset, pk=dataset_id)
        return Response({
            "id": str(ds.id),
            "name": ds.name,
            "original_filename": ds.original_filename,
            "size_bytes": ds.size_bytes,
            "row_count": ds.row_count,
            "columns": ds.columns or [],
            "status": ds.status,
            "profile": ds.profile or {},
            "preview": ds.preview or [],
            "created_at": ds.created_at.isoformat() if ds.created_at else None,
        })

    def delete(self, request, dataset_id):
        ds = get_object_or_404(MiningDataset, pk=dataset_id)
        try:
            if ds.file:
                try:
                    ds.file.delete(save=False)
                except Exception:
                    pass
            ds.delete()
        except Exception:
            return Response({"detail": "Gagal menghapus dataset."}, status=status.HTTP_500_INTERNAL_SERVER_ERROR)
        return Response(status=status.HTTP_204_NO_CONTENT)


class MiningDatasetTrainView(APIView):
    permission_classes = [IsAdminUser]

    def post(self, request, dataset_id):
        ds = get_object_or_404(MiningDataset, pk=dataset_id)
        try:
            alpha = request.data.get("alpha")
            n_estimators = request.data.get("n_estimators", 400)
            if alpha is not None and alpha != "auto":
                try:
                    alpha = float(alpha)
                except Exception:
                    alpha = None
            else:
                alpha = None
            try:
                n_estimators = int(n_estimators)
            except Exception:
                n_estimators = 400
        except Exception:
            alpha = None
            n_estimators = 400

        # Load file
        try:
            import pandas as pd

            file_path = ds.file.path if hasattr(ds.file, "path") else None
            if file_path and os.path.exists(file_path):
                try:
                    df = pd.read_csv(file_path, encoding="utf-8-sig")
                except Exception:
                    df = pd.read_csv(file_path, encoding="utf-8")
            else:
                # Read from storage
                with ds.file.open("r") as f:
                    try:
                        df = pd.read_csv(f, encoding="utf-8-sig")
                    except Exception:
                        f.seek(0)
                        df = pd.read_csv(f, encoding="utf-8")
            df.columns = [str(c).strip().lower() for c in df.columns]
        except Exception:
            return Response({"detail": "Gagal membaca dataset."}, status=status.HTTP_400_BAD_REQUEST)

        try:
            report = mining.train_weights(df, expert_weights=dict(EXPERT_WEIGHTS), alpha=alpha, n_estimators=n_estimators)
        except ValueError as e:
            if str(e) == "MISSING_TARGET":
                return Response({"detail": "Kolom target anxiety_score tidak ditemukan."}, status=status.HTTP_400_BAD_REQUEST)
            return Response({"detail": "Gagal melatih model."}, status=status.HTTP_400_BAD_REQUEST)
        except Exception:
            return Response({"detail": "Gagal melatih model."}, status=status.HTTP_500_INTERNAL_SERVER_ERROR)

        try:
            version = f"v{timezone.now().strftime('%Y%m%d%H%M%S')}"
            param = ParameterSPK.objects.create(
                version=version,
                is_active=False,
                n_samples=report.get("n_valid", 0),
                method=report.get("model", "random_forest"),
                alpha=report.get("alpha", 0.5),
                weights_data=report.get("weights_data", {}),
                weights_expert=report.get("weights_expert", dict(EXPERT_WEIGHTS)),
                weights_final=report.get("weights_final", {}),
                thresholds=dict(DEFAULT_THRESHOLDS),
                validation_metrics=report.get("metrics", {}),
                warnings=report.get("warnings", []),
                config={"source": ds.original_filename},
                dataset=ds,
                model_name="random_forest",
                model_report=report,
                created_by=request.user,
            )
        except Exception:
            return Response({"detail": "Gagal menyimpan parameter."}, status=status.HTTP_500_INTERNAL_SERVER_ERROR)

        return Response(serialize_parameter(param), status=status.HTTP_201_CREATED)


class MiningParameterExpertWeightsView(APIView):
    permission_classes = [IsAdminUser]

    def patch(self, request, param_id):
        param = get_object_or_404(ParameterSPK, pk=param_id)
        try:
            weights = request.data.get("weights") or {}
        except Exception:
            weights = {}
        # Validate
        try:
            from apps.analysis.services import saw

            required = set(saw.RISK_FACTORS)
            if set(weights.keys()) != required:
                return Response({"detail": "Kunci bobot tidak valid."}, status=status.HTTP_400_BAD_REQUEST)
            for k in required:
                v = weights[k]
                fv = float(v)
                if fv < 0:
                    return Response({"detail": "Bobot tidak boleh negatif."}, status=status.HTTP_400_BAD_REQUEST)
            total_w = sum(float(weights[k]) for k in required)
            if total_w <= 0:
                return Response({"detail": "Jumlah bobot harus > 0."}, status=status.HTTP_400_BAD_REQUEST)
        except Exception:
            return Response({"detail": "Bobot tidak valid."}, status=status.HTTP_400_BAD_REQUEST)

        try:
            weights_expert_new = {k: float(weights[k]) for k in required}
            # Normalize expert weights
            total_we = sum(weights_expert_new.values()) or 1.0
            weights_expert_new = {k: weights_expert_new[k] / total_we for k in required}
            weights_data = param.weights_data or {}
            alpha = float(param.alpha) if param.alpha is not None else 0.5
            weights_final = mining.recompute_final_weights(weights_data, weights_expert_new, alpha)
            # Log edit
            config = dict(param.config or {})
            log = list(config.get("expert_edit_log", []))
            log.append({
                "at": timezone.now().isoformat(),
                "by": request.user.username if request.user else None,
                "before": param.weights_expert or {},
                "after": weights_expert_new,
            })
            config["expert_edit_log"] = log
            param.weights_expert = weights_expert_new
            param.weights_final = weights_final
            param.config = config
            param.save()
        except Exception:
            return Response({"detail": "Gagal memperbarui bobot pakar."}, status=status.HTTP_500_INTERNAL_SERVER_ERROR)

        # Invalidate cache if active
        if param.is_active:
            try:
                parameters.invalidate_parameters_cache()
            except Exception:
                pass

        return Response(serialize_parameter(param))


class MiningParameterActivateView(APIView):
    permission_classes = [IsAdminUser]

    def post(self, request, param_id):
        param = get_object_or_404(ParameterSPK, pk=param_id)
        try:
            param.is_active = True
            param.save()
            parameters.invalidate_parameters_cache()
        except Exception:
            return Response({"detail": "Gagal mengaktifkan parameter."}, status=status.HTTP_500_INTERNAL_SERVER_ERROR)
        return Response(serialize_parameter(param))
