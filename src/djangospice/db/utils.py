
def get_object(model_class, object_or_pk):
    if object_or_pk:
        if not isinstance(object_or_pk, model_class):
            # If instance is not of model_class type, assume it's a primary key and fetch the object
            return model_class.objects.get(pk=object_or_pk)
        return object_or_pk  # Return the object if it's already an instance of model_class
    return None  # Return None if the instance is None

