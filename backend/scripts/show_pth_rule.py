import inspect
import site
src = inspect.getsource(site.addpackage)
print(src[:900])
