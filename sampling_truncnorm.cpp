#include <boost/random.hpp>
#include <boost/random/normal_distribution.hpp>
#include <boost/random/uniform_real_distribution.hpp>
#include <boost/math/special_functions/erf.hpp>
#include <Rcpp.h>
#include <chrono>
#include <limits>
#include <omp.h>
#include <cstdint>
#include <array>
#include <string>
#include <stdexcept>
#include <algorithm>

// Standard normal CDF
double normal_cdf(double x) {
    return 0.5 * erfc(-x * M_SQRT1_2);
}

// Inverse CDF for the standard normal distribution
double normal_cdf_inv(double p) {
    return sqrt(2) * boost::math::erf_inv(2 * p - 1);
}

double rtruncnorm_lower_tail_robert(boost::random::mt19937& gen, double alpha) {
    const double proposal_rate = 0.5 * (alpha + std::sqrt(alpha * alpha + 4.0));
    boost::random::uniform_real_distribution<> uniform01(0.0, 1.0);

    while (true) {
        const double u1 = std::max(uniform01(gen), std::numeric_limits<double>::min());
        const double z = alpha - std::log(u1) / proposal_rate;
        const double u2 = uniform01(gen);
        const double accept_prob = std::exp(-0.5 * std::pow(z - proposal_rate, 2.0));
        if (u2 <= accept_prob) {
            return z;
        }
    }
}

// Function to sample from a lower truncated normal distribution (truncated at 0)
double rtruncnorm(boost::random::mt19937& gen, double mean, double sd) {
    if (!std::isfinite(mean) || !std::isfinite(sd) || sd <= 0.0) {
        return std::numeric_limits<double>::quiet_NaN();
    }

    double a = 0.0; // Lower bound for truncation
    double alpha = (a - mean) / sd;

    if (std::isfinite(alpha) && alpha > 5.0) {
        const double z = rtruncnorm_lower_tail_robert(gen, alpha);
        return mean + sd * z;
    }

    const double alpha_cdf = normal_cdf(alpha);
    const double upper = std::nextafter(1.0, 0.0);
    if (!std::isfinite(alpha_cdf) || alpha_cdf >= upper) {
        const double z = rtruncnorm_lower_tail_robert(gen, std::max(alpha, 0.0));
        return mean + sd * z;
    }

    boost::random::uniform_real_distribution<> uniform_dist(alpha_cdf, upper);
    double U = std::min(uniform_dist(gen), upper);
    double sample = mean + sd * normal_cdf_inv(U);

    if (!std::isfinite(sample)) {
        const double z = rtruncnorm_lower_tail_robert(gen, std::max(alpha, 0.0));
        sample = mean + sd * z;
    }

    if (sample < 0.0 && sample > -1e-12) {
        sample = 0.0;
    }

    return sample;
}

namespace {
std::uint64_t g_sampling_truncnorm_base_seed = 777ULL;
// One counter is consumed per exported sampling invocation, before OpenMP.
// Setters reset this state; the first call retains the historical seed mapping.
const std::array<int, 1> k_stream_ids = {{7001}};
std::array<std::uint64_t, 1> g_call_counts = {{}};

std::uint64_t parse_u64_state(SEXP value, const char* label) {
    if (TYPEOF(value) != STRSXP || Rf_xlength(value) != 1 || STRING_ELT(value, 0) == NA_STRING) {
        Rcpp::stop("%s must be one unsigned-decimal character value", label);
    }
    const std::string raw = Rcpp::as<std::string>(value);
    if (raw.empty() || raw.find_first_not_of("0123456789") != std::string::npos) {
        Rcpp::stop("%s must be unsigned decimal", label);
    }
    try {
        std::size_t used = 0;
        const unsigned long long parsed = std::stoull(raw, &used, 10);
        if (used != raw.size()) Rcpp::stop("Invalid unsigned state field: %s", label);
        return static_cast<std::uint64_t>(parsed);
    } catch (const std::exception&) {
        Rcpp::stop("Unsigned state field out of range: %s", label);
    }
    return 0;  // Rcpp::stop does not return.
}

std::uint64_t next_call_id(std::uint64_t stream_id) {
    for (std::size_t i = 0; i < k_stream_ids.size(); ++i) {
        if (stream_id == static_cast<std::uint64_t>(k_stream_ids[i])) {
            if (g_call_counts[i] == std::numeric_limits<std::uint64_t>::max()) {
                Rcpp::stop("sampling_truncnorm: call counter exhausted");
            }
            return g_call_counts[i]++;
        }
    }
    Rcpp::stop("sampling_truncnorm: unknown RNG stream");
    return 0;
}

inline std::uint64_t splitmix64(std::uint64_t x) {
    x += 0x9e3779b97f4a7c15ULL;
    x = (x ^ (x >> 30)) * 0xbf58476d1ce4e5b9ULL;
    x = (x ^ (x >> 27)) * 0x94d049bb133111ebULL;
    return x ^ (x >> 31);
}

inline unsigned int derive_seed(std::uint64_t stream_id, std::uint64_t index_id, std::uint64_t call_id) {
    std::uint64_t key = g_sampling_truncnorm_base_seed ^ (stream_id * 0x9e3779b97f4a7c15ULL) ^ index_id;
    if (call_id != 0ULL) key ^= splitmix64(call_id ^ 0xd1b54a32d192ed03ULL);
    std::uint64_t mixed = splitmix64(key);
    return static_cast<unsigned int>(mixed & 0xffffffffULL);
}
}  // namespace

// [[Rcpp::export]]
void set_sampling_truncnorm_seed(double seed) {
    if (!R_finite(seed)) {
        Rcpp::stop("set_sampling_truncnorm_seed: seed must be finite");
    }
    if (seed < 0) {
        seed = -seed;
    }
    g_sampling_truncnorm_base_seed = static_cast<std::uint64_t>(std::llround(seed));
    g_call_counts.fill(0ULL);
}
// Explicit checkpoint/restore covers this module only, never R's GIG RNG.
// Decimal strings preserve uint64 values beyond R's exact-double range.
// [[Rcpp::export]]
Rcpp::List get_sampling_truncnorm_state() {
    Rcpp::IntegerVector ids(k_stream_ids.size());
    Rcpp::CharacterVector counts(k_stream_ids.size());
    for (std::size_t i = 0; i < k_stream_ids.size(); ++i) {
        ids[i] = k_stream_ids[i];
        counts[i] = std::to_string(g_call_counts[i]);
    }
    return Rcpp::List::create(
        Rcpp::Named("schema_version") = 1,
        Rcpp::Named("module") = "sampling_truncnorm",
        Rcpp::Named("algorithm") = "splitmix64_call_stream_v1",
        Rcpp::Named("base_seed") = std::to_string(g_sampling_truncnorm_base_seed),
        Rcpp::Named("stream_ids") = ids,
        Rcpp::Named("call_counts") = counts);
}

// [[Rcpp::export]]
void set_sampling_truncnorm_state(Rcpp::List state) {
    const char* fields[] = {"schema_version", "module", "algorithm", "base_seed", "stream_ids", "call_counts"};
    for (const char* field : fields) if (!state.containsElementNamed(field)) Rcpp::stop("Missing RNG state field: %s", field);
    if (Rcpp::as<double>(state["schema_version"]) != 1.0 ||
        Rcpp::as<std::string>(state["module"]) != "sampling_truncnorm" ||
        Rcpp::as<std::string>(state["algorithm"]) != "splitmix64_call_stream_v1") {
        Rcpp::stop("sampling_truncnorm: incompatible RNG state");
    }
    const std::uint64_t seed = parse_u64_state(state["base_seed"], "base_seed");
    Rcpp::IntegerVector ids = state["stream_ids"];
    SEXP counts_sexp = state["call_counts"];
    if (TYPEOF(counts_sexp) != STRSXP || ids.size() != static_cast<R_xlen_t>(k_stream_ids.size()) ||
        Rf_xlength(counts_sexp) != static_cast<R_xlen_t>(k_stream_ids.size())) {
        Rcpp::stop("sampling_truncnorm: invalid stream state dimensions");
    }
    Rcpp::CharacterVector counts(counts_sexp);
    std::array<std::uint64_t, 1> restored;
    for (std::size_t i = 0; i < k_stream_ids.size(); ++i) {
        if (ids[i] != k_stream_ids[i]) Rcpp::stop("sampling_truncnorm: incompatible stream IDs");
        Rcpp::CharacterVector value = Rcpp::CharacterVector::create(counts[i]);
        restored[i] = parse_u64_state(value, "call_counts");
    }
    // Commit only after every field validates, so rejected states are atomic.
    g_sampling_truncnorm_base_seed = seed;
    g_call_counts = restored;
}


// [[Rcpp::export]]
Rcpp::NumericMatrix sample_truncnorm_icdf(int n_samp, int TT, Rcpp::NumericVector sts_mu, Rcpp::NumericVector sts_sig2) {
    if (sts_mu.size() != TT || sts_sig2.size() != TT) {
        Rcpp::stop("Length of sts_mu and sts_sig2 must be equal to TT");
    }
    for (int t = 0; t < TT; ++t) {
        if (!R_finite(sts_mu[t])) {
            Rcpp::stop("sample_truncnorm_icdf: sts_mu contains non-finite values");
        }
        if (!R_finite(sts_sig2[t]) || sts_sig2[t] <= 0.0) {
            Rcpp::stop("sample_truncnorm_icdf: sts_sig2 must be finite and strictly positive");
        }
    }
    Rcpp::NumericMatrix samples(n_samp, TT);

    const std::uint64_t call_id = next_call_id(7001ULL);
    #pragma omp parallel
    {
        int thread = omp_get_thread_num();
        boost::random::mt19937 gen(derive_seed(7001ULL, static_cast<std::uint64_t>(thread), call_id));

        // Pre-calculate the standard deviations
        std::vector<double> std_devs(TT);
        for (int t = 0; t < TT; ++t) {
            std_devs[t] = std::sqrt(sts_sig2[t]);
        }

        #pragma omp for collapse(2) schedule(static)
        for (int t = 0; t < TT; ++t) {
            for (int i = 0; i < n_samp; ++i) {
                double mean = sts_mu[t];
                double sd = std_devs[t];
                const double sample = rtruncnorm(gen, mean, sd);
                if (!std::isfinite(sample) || sample < 0.0) {
                    samples(i, t) = std::numeric_limits<double>::quiet_NaN();
                } else {
                    samples(i, t) = sample;
                }
            }
        }
    }

    for (int t = 0; t < TT; ++t) {
        for (int i = 0; i < n_samp; ++i) {
            if (!R_finite(samples(i, t)) || samples(i, t) < 0.0) {
                Rcpp::stop("sample_truncnorm_icdf: produced invalid truncated-normal draws");
            }
        }
    }

    return samples;
}

// Backward-compatible alias (icdf sampler).
// [[Rcpp::export]]
Rcpp::NumericMatrix sample_truncnorm(int n_samp, int TT, Rcpp::NumericVector sts_mu, Rcpp::NumericVector sts_sig2) {
    return sample_truncnorm_icdf(n_samp, TT, sts_mu, sts_sig2);
}
