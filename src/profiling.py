"""Portable process memory evidence; label cumulative peaks explicitly."""
import sys

def memory_evidence():
    try:
        import resource
        value=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss
        return {'process_peak_rss_mb':round(value/(1024**2 if sys.platform=='darwin' else 1024),2),
                'memory_measure':'cumulative process peak RSS, not incremental stage allocation'}
    except ImportError:
        import psutil
        return {'process_rss_end_mb':round(psutil.Process().memory_info().rss/1024**2,2),
                'memory_measure':'RSS at stage end; cumulative peak unavailable on this platform'}
