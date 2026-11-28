from rest_framework import serializers


class RecordIdField(serializers.IntegerField):
    def __init__(self, **kwargs):
        super().__init__(min_value=1, max_value=9223372036854775807, **kwargs)


class SearchQuery(serializers.Serializer):
    search = serializers.CharField(max_length=160, allow_blank=True, required=False)


def list_filters(view, serializer_class):
    if view.action != "list":
        return {}
    serializer = serializer_class(data=view.request.query_params.dict())
    serializer.is_valid(raise_exception=True)
    return serializer.validated_data
