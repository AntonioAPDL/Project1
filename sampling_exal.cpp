// [[Rcpp::plugins(cpp14)]]
#include <RcppArmadillo.h>
#include <boost/random.hpp>
#include <boost/math/special_functions/erf.hpp>
#include <boost/math/distributions/normal.hpp>
#include <boost/math/special_functions/bessel.hpp>
#include <boost/random/uniform_01.hpp>
#include <omp.h>
#include <cmath>
#include <chrono>
#include <limits>
#include <cstdint>
#include <array>
#include <string>
#include <stdexcept>

// [[Rcpp::depends(RcppArmadillo)]]
// [[Rcpp::depends(BH)]]

using namespace Rcpp;
using namespace arma;

namespace {
std::uint64_t g_sampling_exal_base_seed = 777ULL;
// One counter is consumed per exported sampling invocation, before OpenMP.
// Setters reset this state; the first call retains the historical seed mapping.
const std::array<int, 6> k_stream_ids = {{1001, 2001, 3001, 4001, 5001, 6001}};
std::array<std::uint64_t, 6> g_call_counts = {{}};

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
                Rcpp::stop("sampling_exal: call counter exhausted");
            }
            return g_call_counts[i]++;
        }
    }
    Rcpp::stop("sampling_exal: unknown RNG stream");
    return 0;
}

inline std::uint64_t splitmix64(std::uint64_t x) {
    x += 0x9e3779b97f4a7c15ULL;
    x = (x ^ (x >> 30)) * 0xbf58476d1ce4e5b9ULL;
    x = (x ^ (x >> 27)) * 0x94d049bb133111ebULL;
    return x ^ (x >> 31);
}

inline unsigned int derive_seed(std::uint64_t stream_id, std::uint64_t index_id, std::uint64_t call_id) {
    std::uint64_t key = g_sampling_exal_base_seed ^ (stream_id * 0x9e3779b97f4a7c15ULL) ^ index_id;
    if (call_id != 0ULL) key ^= splitmix64(call_id ^ 0xd1b54a32d192ed03ULL);
    std::uint64_t mixed = splitmix64(key);
    return static_cast<unsigned int>(mixed & 0xffffffffULL);
}

arma::mat chol_with_jitter(const arma::mat& covariance) {
    arma::mat S = 0.5 * (covariance + covariance.t());
    if (!S.is_finite()) {
        S.elem(arma::find_nonfinite(S)).zeros();
    }

    double diag_scale = arma::mean(arma::abs(S.diag()));
    if (!std::isfinite(diag_scale) || diag_scale <= 0.0) diag_scale = 1.0;
    const double base_jitter = 1e-10 * diag_scale + 1e-12;
    arma::mat I = arma::eye<arma::mat>(S.n_rows, S.n_cols);

    arma::mat L;
    for (int k = 0; k < 8; ++k) {
        double jitter = (k == 0) ? 0.0 : base_jitter * std::pow(10.0, static_cast<double>(k - 1));
        if (arma::chol(L, S + jitter * I, "lower")) {
            return L;
        }
    }

    arma::vec eigval;
    arma::mat eigvec;
    if (arma::eig_sym(eigval, eigvec, S)) {
        for (arma::uword i = 0; i < eigval.n_elem; ++i) {
            if (!std::isfinite(eigval(i)) || eigval(i) < base_jitter) eigval(i) = base_jitter;
        }
        arma::mat S_psd = eigvec * arma::diagmat(eigval) * eigvec.t();
        if (arma::chol(L, S_psd + base_jitter * I, "lower")) {
            return L;
        }
    }

    arma::vec d = arma::abs(S.diag());
    for (arma::uword i = 0; i < d.n_elem; ++i) {
        if (!std::isfinite(d(i)) || d(i) < base_jitter) d(i) = base_jitter;
    }
    return arma::diagmat(arma::sqrt(d));
}
}  // namespace

// [[Rcpp::export]]
void set_sampling_exal_seed(double seed) {
    if (!R_finite(seed)) {
        Rcpp::stop("set_sampling_exal_seed: seed must be finite");
    }
    if (seed < 0) {
        seed = -seed;
    }
    g_sampling_exal_base_seed = static_cast<std::uint64_t>(std::llround(seed));
    g_call_counts.fill(0ULL);
}
// Explicit checkpoint/restore covers this module only, never R's GIG RNG.
// Decimal strings preserve uint64 values beyond R's exact-double range.
// [[Rcpp::export]]
Rcpp::List get_sampling_exal_state() {
    Rcpp::IntegerVector ids(k_stream_ids.size());
    Rcpp::CharacterVector counts(k_stream_ids.size());
    for (std::size_t i = 0; i < k_stream_ids.size(); ++i) {
        ids[i] = k_stream_ids[i];
        counts[i] = std::to_string(g_call_counts[i]);
    }
    return Rcpp::List::create(
        Rcpp::Named("schema_version") = 1,
        Rcpp::Named("module") = "sampling_exal",
        Rcpp::Named("algorithm") = "splitmix64_call_stream_v1",
        Rcpp::Named("base_seed") = std::to_string(g_sampling_exal_base_seed),
        Rcpp::Named("stream_ids") = ids,
        Rcpp::Named("call_counts") = counts);
}

// [[Rcpp::export]]
void set_sampling_exal_state(Rcpp::List state) {
    const char* fields[] = {"schema_version", "module", "algorithm", "base_seed", "stream_ids", "call_counts"};
    for (const char* field : fields) if (!state.containsElementNamed(field)) Rcpp::stop("Missing RNG state field: %s", field);
    if (Rcpp::as<double>(state["schema_version"]) != 1.0 ||
        Rcpp::as<std::string>(state["module"]) != "sampling_exal" ||
        Rcpp::as<std::string>(state["algorithm"]) != "splitmix64_call_stream_v1") {
        Rcpp::stop("sampling_exal: incompatible RNG state");
    }
    const std::uint64_t seed = parse_u64_state(state["base_seed"], "base_seed");
    Rcpp::IntegerVector ids = state["stream_ids"];
    SEXP counts_sexp = state["call_counts"];
    if (TYPEOF(counts_sexp) != STRSXP || ids.size() != static_cast<R_xlen_t>(k_stream_ids.size()) ||
        Rf_xlength(counts_sexp) != static_cast<R_xlen_t>(k_stream_ids.size())) {
        Rcpp::stop("sampling_exal: invalid stream state dimensions");
    }
    Rcpp::CharacterVector counts(counts_sexp);
    std::array<std::uint64_t, 6> restored;
    for (std::size_t i = 0; i < k_stream_ids.size(); ++i) {
        if (ids[i] != k_stream_ids[i]) Rcpp::stop("sampling_exal: incompatible stream IDs");
        Rcpp::CharacterVector value = Rcpp::CharacterVector::create(counts[i]);
        restored[i] = parse_u64_state(value, "call_counts");
    }
    // Commit only after every field validates, so rejected states are atomic.
    g_sampling_exal_base_seed = seed;
    g_call_counts = restored;
}


double psi(double x, double alpha, double lambda) {
    return -alpha * (cosh(x) - 1) - lambda * (exp(x) - x - 1);
}

double dpsi(double x, double alpha, double lambda) {
    return -alpha * sinh(x) - lambda * (exp(x) - 1);
}

double g(double x, double sd, double td, double f1, double f2) {
    if (x >= -sd && x <= td) {
        return 1.0;
    } else if (x > td) {
        return f1;
    } else if (x < -sd) {
        return f2;
    }
    return 0.0; // This should not happen
}

double sample_gig_devroye(double p, double a, double b) {
    double lambda = p;
    double omega = sqrt(a * b);
    double alpha = sqrt(omega * omega + lambda * lambda) - lambda;
    double t, s;

    // Find t
    double x = -psi(1.0, alpha, lambda);
    if (x >= 0.5 && x <= 2.0) {
        t = 1.0;
    } else if (x > 2.0) {
        t = sqrt(2.0 / (alpha + lambda));
    } else {
        t = log(4.0 / (alpha + 2.0 * lambda));
    }

    // Find s
    x = -psi(-1.0, alpha, lambda);
    if (x >= 0.5 && x <= 2.0) {
        s = 1.0;
    } else if (x > 2.0) {
        s = sqrt(4.0 / (alpha * cosh(1.0) + lambda));
    } else {
        s = std::min(1.0 / lambda, log(1.0 + 1.0 / alpha + sqrt(1.0 / (alpha * alpha) + 2.0 / alpha)));
    }

    double eta = -psi(t, alpha, lambda);
    double zeta = -dpsi(t, alpha, lambda);
    double theta = -psi(-s, alpha, lambda);
    double xi = dpsi(-s, alpha, lambda);

    double p_const = 1.0 / xi;
    double r = 1.0 / zeta;
    double td = t - r * eta;
    double sd = s - p_const * theta;
    double q = td + sd;

    double X, U, V, W;
    bool done = false;
    while (!done) {
        U = R::runif(0.0, 1.0);
        V = R::runif(0.0, 1.0);
        W = R::runif(0.0, 1.0);
        if (U < q / (p_const + q + r)) {
            X = -sd + q * V;
        } else if (U < (q + r) / (p_const + q + r)) {
            X = td - r * log(V);
        } else {
            X = -sd + p_const * log(V);
        }

        double f1 = exp(-eta - zeta * (X - t));
        double f2 = exp(-theta + xi * (X + s));
        if ((W * g(X, sd, td, f1, f2)) <= exp(psi(X, alpha, lambda))) {
            done = true;
        }
    }

    return exp(X) * (lambda / omega + sqrt(1.0 + (lambda / omega) * (lambda / omega))) / sqrt(a / b);
}

// [[Rcpp::export]]
Rcpp::NumericMatrix sample_gig_devroye_vector(int n_samples, double p, double a, Rcpp::NumericVector b_vec) {
    // Uses R's RNG (R::runif) internally; keep this single-threaded for
    // determinism and thread-safety.
    Rcpp::RNGScope rng_scope;
    int TT = b_vec.size();
    Rcpp::NumericMatrix samples(n_samples, TT);

    for (int t = 0; t < TT; ++t) {
        for (int i = 0; i < n_samples; ++i) {
            samples(i, t) = sample_gig_devroye(p, a, b_vec[t]);
        }
    }

    return samples;
}


double rtruncnorm(boost::random::mt19937& gen, double mean, double sd, double a, double b) {
    boost::random::normal_distribution<> normal_dist(mean, sd);

    double sample;
    do {
        sample = normal_dist(gen);
    } while (sample < a || sample > b);

    return sample;
}

// [[Rcpp::export]]
Rcpp::NumericMatrix sample_truncnorm_reject(int n_samp, int TT, Rcpp::NumericVector sts_mu, Rcpp::NumericVector sts_sig2) {
    if (sts_mu.size() != TT || sts_sig2.size() != TT) {
        Rcpp::stop("Length of sts_mu and sts_sig2 must be equal to TT");
    }
    Rcpp::NumericMatrix samples(n_samp, TT);

    const std::uint64_t call_id = next_call_id(1001ULL);
    #pragma omp parallel
    {
        int thread = omp_get_thread_num();
        boost::random::mt19937 gen(derive_seed(1001ULL, static_cast<std::uint64_t>(thread), call_id));

        #pragma omp for collapse(2) schedule(static)
        for (int t = 0; t < TT; ++t) {
            for (int i = 0; i < n_samp; ++i) {
                double mean = sts_mu[t];
                double sd = std::sqrt(sts_sig2[t]);
                samples(i, t) = rtruncnorm(gen, mean, sd, 0.0, R_PosInf);
            }
        }
    }

    return samples;
}

double rasym_laplace(boost::random::mt19937& gen, double mu, double sigma, double tau) {
    boost::random::uniform_01<> uniform_dist;
    double U = uniform_dist(gen);
    if (U < tau) {
        return mu + sigma / (1-tau) * std::log(1/tau*U);
    } else {
        return mu - sigma / tau * std::log(1/(1-tau)*(1 - U));
    }
}

double log_g(double gam) {
    boost::math::normal_distribution<> normal_dist;
    double cdf_val = cdf(normal_dist, -std::abs(gam));
    return std::log(2) + std::log(cdf_val) + 0.5 * gam * gam;
}

double p_fn(double p0, double gam) {
    double log_g_val = log_g(gam);
    return (p0 - (gam < 0)) / std::exp(log_g_val) + (gam < 0);
}

double A_fn(double p0, double gam) {
    double temp_p = p_fn(p0, gam);
    return (1 - 2 * temp_p) / (temp_p * (1 - temp_p));
}

double B_fn(double p0, double gam) {
    double temp_p = p_fn(p0, gam);
    return 2 / (temp_p * (1 - temp_p));
}

double C_fn(double p0, double gam) {
    double temp_p = p_fn(p0, gam);
    return 1 / ((gam > 0) - temp_p);
}

// [[Rcpp::export]]
arma::cube sample_multivariate_normal(int n_samp, int TT, arma::cube sC, arma::mat sm, int p, int J) {
    arma::cube samp_theta(p + J, TT, n_samp, arma::fill::zeros);
    
    const std::uint64_t call_id = next_call_id(2001ULL);
    #pragma omp parallel
    {
        int thread = omp_get_thread_num();
        boost::random::mt19937 gen(derive_seed(2001ULL, static_cast<std::uint64_t>(thread), call_id));
        boost::random::normal_distribution<> normal_dist(0.0, 1.0);
        
        #pragma omp for
        for (int t = 0; t < TT; ++t) {
            arma::mat LL = chol_with_jitter(sC.slice(t));
            for (int i = 0; i < n_samp; ++i) {
                arma::vec z(p + J, arma::fill::zeros);
                for (int j = 0; j < p + J; ++j) {
                    z[j] = normal_dist(gen);
                }
                samp_theta.slice(i).col(t) = sm.col(t) + LL * z;
            }
        }
    }
    
    return samp_theta;
}

// Parallelized samp_post_pred function
// [[Rcpp::export]]
arma::cube samp_post_pred(int n_samp, int TT, int p, int J, arma::cube samp_theta, arma::cube FF, 
                          arma::mat samp_sigma, double p0, arma::mat samp_gamma, arma::cube samp_sts) {

    arma::cube samp_post_pred(J + 1, TT, n_samp, arma::fill::zeros);
    
    const std::uint64_t call_id = next_call_id(3001ULL);
    #pragma omp parallel
    {
        int thread = omp_get_thread_num();
        boost::random::mt19937 gen(derive_seed(3001ULL, static_cast<std::uint64_t>(thread), call_id));
        
        #pragma omp for collapse(2)
        for (int j = 0; j <= J; ++j) {
            for (int t = 0; t < TT; ++t) {
                arma::vec FF_jt = FF.slice(t).col(j);

                for (int i = 0; i < n_samp; ++i) {
                    arma::vec theta_jt = samp_theta.slice(i).col(t);
                    
                    double xb = arma::dot(FF_jt, theta_jt);
                    double p_fn_value = p_fn(p0, samp_gamma(j, i));
                    double C_fn_value = C_fn(p0, samp_gamma(j, i));
                    double loc_param = xb + C_fn_value * std::abs(samp_gamma(j, i)) * samp_sts(j, t, i) * samp_sigma(j, i)+samp_sigma(j, i)*rasym_laplace(gen,0, 1, p_fn_value);
                    double result_value = loc_param;
                    samp_post_pred(j, t, i) = result_value;
                }
            }
        }
    }
    
    return samp_post_pred;
}

// Parallelized generate_samples function
// [[Rcpp::export]]
Rcpp::List generate_samples(int n_samp, int TT, int p, int J, arma::cube FF, arma::cube sC, arma::mat sm, 
                            arma::mat samp_sigma, double p0, arma::mat samp_gamma, arma::cube samp_sts) {
    
    arma::cube samp_theta = sample_multivariate_normal(n_samp, TT, sC, sm, p, J);
    arma::cube samp_post_pred_result = samp_post_pred(n_samp, TT, p, J, samp_theta, FF, samp_sigma, p0, samp_gamma, samp_sts);
    
    return Rcpp::List::create(Rcpp::Named("samp_theta") = samp_theta, Rcpp::Named("samp_post_pred") = samp_post_pred_result);
}


// New samp_post_pred_synth function
// [[Rcpp::export]]
Rcpp::List samp_post_pred_synth(int n_samp, int k_forecast, int p_ens, int J, arma::cube samp_theta_ens, arma::cube FF_ens, 
                                arma::mat samp_sigma, double p0, arma::mat samp_gamma, Rcpp::List samp_sts_ens) {

    Rcpp::List samp_post_pred_result_ens(J);

    const std::uint64_t call_id = next_call_id(4001ULL);
    #pragma omp parallel
    {
        int thread = omp_get_thread_num();
        boost::random::mt19937 gen(derive_seed(4001ULL, static_cast<std::uint64_t>(thread), call_id));
        
        #pragma omp for
        for (int j = 0; j < J; ++j) {
            arma::cube curr_samp_sts_ens = Rcpp::as<arma::cube>(samp_sts_ens[j]);
            int n_columns = curr_samp_sts_ens.n_cols;
            arma::cube samp_post_pred_j(k_forecast, n_columns, n_samp, arma::fill::zeros);

            for (int k = 0; k < n_columns; ++k) {
                for (int t = 0; t < k_forecast; ++t) {
                    arma::vec FF_jt = FF_ens.slice(t).col(j);

                    for (int i = 0; i < n_samp; ++i) {
                        arma::vec theta_jt = samp_theta_ens.slice(i).col(t);
                        double xb = arma::dot(FF_jt, theta_jt);
                        double p_fn_value = p_fn(p0, samp_gamma(j, i));
                        double C_fn_value = C_fn(p0, samp_gamma(j, i));
                        double loc_param = xb + C_fn_value * std::abs(samp_gamma(j, i)) * curr_samp_sts_ens(k, t, i) * samp_sigma(j, i) 
                                           + samp_sigma(j, i) * rasym_laplace(gen, 0, 1, p_fn_value);
                        samp_post_pred_j(t, k, i) = loc_param;
                    }
                }
            }
            samp_post_pred_result_ens[j] = samp_post_pred_j;
        }
    }
    
    return samp_post_pred_result_ens;
}

// Modify the generate_synth_samples function to use samp_post_pred_synth
// [[Rcpp::export]]
Rcpp::List generate_synth_samples(int n_samp, int TT, int p, int J, arma::cube FF, arma::cube sC, arma::mat sm, 
                                  arma::mat samp_sigma, double p0, arma::mat samp_gamma, arma::cube samp_sts,
                                  Rcpp::List samp_sts_ens, int k_forecast, int p_ens, arma::cube FF_ens, 
                                  arma::cube sC_ens, arma::mat sm_ens) {
    
    arma::cube samp_theta = sample_multivariate_normal(n_samp, TT, sC, sm, p, J);
    arma::cube samp_theta_ens = sample_multivariate_normal(n_samp, k_forecast, sC_ens, sm_ens, p_ens, J);

    // arma::cube samp_post_pred_result = samp_post_pred(n_samp, TT, p, J, samp_theta, FF, samp_sigma, p0, samp_gamma, samp_sts);
    // Rcpp::List samp_post_pred_result_ens = samp_post_pred_synth(n_samp, k_forecast, p_ens, J, samp_theta_ens, FF_ens, samp_sigma, p0, samp_gamma, samp_sts_ens);
        
    return Rcpp::List::create(Rcpp::Named("samp_theta") = samp_theta, 
                              Rcpp::Named("samp_theta_ens") = samp_theta_ens); 
                            //   Rcpp::Named("samp_post_pred") = samp_post_pred_result,
                            //   Rcpp::Named("samp_post_pred_ens") = samp_post_pred_result_ens);
}

// [[Rcpp::export]]
Rcpp::List generate_synth_samples_retro_part(int n_samp, int TT, int p, int J, arma::cube sC, arma::mat sm) {
    arma::cube samp_theta = sample_multivariate_normal(n_samp, TT, sC, sm, p, J);
    return Rcpp::List::create(Rcpp::Named("samp_theta") = samp_theta); 
}


// [[Rcpp::export]]
Rcpp::List generate_synth_samples_forecast_part(int n_samp, int J, int k_forecast, int p_ens, 
                                  arma::cube sC_ens, arma::mat sm_ens) {
    arma::cube samp_theta_ens = sample_multivariate_normal(n_samp, k_forecast, sC_ens, sm_ens, p_ens, J);
    return Rcpp::List::create(Rcpp::Named("samp_theta_ens") = samp_theta_ens); 
}


// Remove or comment out unused variable in samp_post_pred_extended function
// [[Rcpp::export]]
arma::cube samp_post_pred_extended(int n_samp, int TT, int p, int J, 
                                   arma::cube samp_theta, arma::cube FF, 
                                   arma::mat samp_sigma, double p0, 
                                   arma::mat samp_gamma, arma::cube samp_sts, 
                                   arma::cube samp_uts) {
    
    arma::cube samp_post_pred(J + 1, TT, n_samp, arma::fill::zeros);
    
    const std::uint64_t call_id = next_call_id(5001ULL);
    #pragma omp parallel
    {
        int thread = omp_get_thread_num();
        boost::random::mt19937 gen(derive_seed(5001ULL, static_cast<std::uint64_t>(thread), call_id));
        boost::random::normal_distribution<> normal_dist(0.0, 1.0);
        
        #pragma omp for collapse(2)
        for (int j = 0; j <= J; ++j) {
            for (int t = 0; t < TT; ++t) {
                arma::vec FF_jt = FF.slice(t).col(j);
                
                for (int i = 0; i < n_samp; ++i) {
                    arma::vec theta_jt = samp_theta.slice(i).col(t);
                    
                    double xb = arma::dot(FF_jt, theta_jt);
                    // Commented out the unused variable
                    // double p_fn_value = p_fn(p0, samp_gamma(j, i));
                    double A_fn_value = A_fn(p0, samp_gamma(j, i));
                    double B_fn_value = B_fn(p0, samp_gamma(j, i));
                    double C_fn_value = C_fn(p0, samp_gamma(j, i));
                    double loc_param = xb + C_fn_value * std::abs(samp_gamma(j, i)) * samp_sts(j, t, i) * samp_sigma(j, i) + A_fn_value * samp_uts(j, t, i);
                    double sd_param = std::sqrt(samp_sigma(j, i) * B_fn_value * samp_uts(j, t, i));
                    double sample = loc_param + sd_param * normal_dist(gen);
                    
                    samp_post_pred(j, t, i) = sample;
                }
            }
        }
    }   
    return samp_post_pred;
}

// Parallelized generate_samples function
// [[Rcpp::export]]
Rcpp::List generate_samples_ext(int n_samp, int TT, int p, int J, arma::cube FF, arma::cube sC, arma::mat sm, 
                            arma::mat samp_sigma, double p0, arma::mat samp_gamma, arma::cube samp_sts, arma::cube samp_uts) {
    
    arma::cube samp_theta = sample_multivariate_normal(n_samp, TT, sC, sm, p, J);
    arma::cube samp_post_pred_result = samp_post_pred_extended(n_samp, TT, p, J, samp_theta, FF, samp_sigma, p0, samp_gamma, samp_sts, samp_uts);
    
    return Rcpp::List::create(Rcpp::Named("samp_theta") = samp_theta, Rcpp::Named("samp_post_pred") = samp_post_pred_result);
}


// [[Rcpp::export]]
arma::cube DISC_sample_multivariate_normal(int n_samp, int TT, arma::cube sC, arma::mat sm, int n) {
    arma::cube samp_theta(n, TT, n_samp, arma::fill::zeros);
    
    const std::uint64_t call_id = next_call_id(6001ULL);
    #pragma omp parallel
    {
        int thread = omp_get_thread_num();
        boost::random::mt19937 gen(derive_seed(6001ULL, static_cast<std::uint64_t>(thread), call_id));
        boost::random::normal_distribution<> normal_dist(0.0, 1.0);
        
        #pragma omp for
        for (int t = 0; t < TT; ++t) {
            arma::mat LL = chol_with_jitter(sC.slice(t));
            for (int i = 0; i < n_samp; ++i) {
                arma::vec z(n, arma::fill::zeros);
                for (int j = 0; j < n; ++j) {
                    z[j] = normal_dist(gen);
                }
                samp_theta.slice(i).col(t) = sm.col(t) + LL * z;
            }
        }
    }
    
    return samp_theta;
}

// [[Rcpp::export]]
Rcpp::List DISC_generate_synth_samples_retro_part(int n_samp, int TT, int n, arma::cube sC, arma::mat sm) {
    arma::cube samp_theta = DISC_sample_multivariate_normal(n_samp, TT, sC, sm, n);
    return Rcpp::List::create(Rcpp::Named("samp_theta") = samp_theta); 
}
