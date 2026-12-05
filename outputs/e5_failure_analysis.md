# E5 - Failure analysis

## Q002 (text) - cause: `wrong_evidence`
- question: Which defect ID is fixed in O-DU build R24.5.325?
- gold: DEF-87139 (release_note_325.pdf p.1, gold rank 1)
- system: [2] ISS-325-5 is fixed in O-DU build R24.5.325.
- proposed fix: The right chunk was retrieved but the answer used another unit (caption, other row or other modality). Strengthen modality routing, compress context harder, or add a table/figure few-shot demo to the prompt.

## Q003 (text) - cause: `wrong_evidence`
- question: Which defect ID is fixed in O-DU build R25.3.763?
- gold: DEF-79228 (release_note_763.pdf p.1, gold rank 2)
- system: [1] ISS-763-1 is fixed in O-DU build R25.3.763.
- proposed fix: The right chunk was retrieved but the answer used another unit (caption, other row or other modality). Strengthen modality routing, compress context harder, or add a table/figure few-shot demo to the prompt.

## Q011 (text) - cause: `generation_error`
- question: Which DNN was configured on the UPF in Lab-658?
- gold: mec.edge658 (core_pdu_lab658.pptx p.2, gold rank 1)
- system: The DNN configured on the UPF in Lab-658 was [1].
- proposed fix: Context contained the value but the generator paraphrased or picked a neighbouring value. Add an instruction to copy values with units exactly; use the optimised prompt.

## Q027 (image) - cause: `false_refusal`
- question: Which worst hour is annotated in the handover trend chart of Cluster-167?
- gold: 10:00 (ho_kpi_cluster167.pdf p.3, gold rank 1)
- system: I could not find evidence for this in the indexed documents.
- proposed fix: Evidence was present but the output guard refused (low grounding / no citation). Lower min_grounding slightly or repair citations; check that the model copies values verbatim.

## Q028 (image) - cause: `false_refusal`
- question: Which VLAN carries the fronthaul traffic in the topology diagram of Site-195?
- gold: VLAN 2195 (fh_test_site195.pdf p.3, gold rank 1)
- system: I could not find evidence for this in the indexed documents.
- proposed fix: Evidence was present but the output guard refused (low grounding / no citation). Lower min_grounding slightly or repair citations; check that the model copies values verbatim.

## Q029 (image) - cause: `false_refusal`
- question: Which worst hour is annotated in the handover trend chart of Cluster-801?
- gold: 20:00 (ho_kpi_cluster801.pdf p.3, gold rank 1)
- system: I could not find evidence for this in the indexed documents.
- proposed fix: Evidence was present but the output guard refused (low grounding / no citation). Lower min_grounding slightly or repair citations; check that the model copies values verbatim.

## Q030 (image) - cause: `false_refusal`
- question: Which worst hour is annotated in the handover trend chart of Cluster-925?
- gold: 8:00 (ho_kpi_cluster925.pdf p.3, gold rank 1)
- system: I could not find evidence for this in the indexed documents.
- proposed fix: Evidence was present but the output guard refused (low grounding / no citation). Lower min_grounding slightly or repair citations; check that the model copies values verbatim.

## Q032 (image) - cause: `wrong_evidence`
- question: What T3560 timer value is shown in the registration call flow of Lab-989?
- gold: 6 s (core_pdu_lab989.pptx p.4, gold rank 1)
- system: The T3560 timer value shown in the registration call flow of Lab-989 is 6 seconds [3].
- proposed fix: The right chunk was retrieved but the answer used another unit (caption, other row or other modality). Strengthen modality routing, compress context harder, or add a table/figure few-shot demo to the prompt.

## Q034 (image) - cause: `generation_error`
- question: What timeout is shown for the Report Upload stage in the CI pipeline figure of module 982?
- gold: 30 min (rf_training_module982.pptx p.4, gold rank 1)
- system: [1] The timeout for the Report Upload stage in the CI pipeline figure of module 982 is 30 minutes.
- proposed fix: Context contained the value but the generator paraphrased or picked a neighbouring value. Add an instruction to copy values with units exactly; use the optimised prompt.

## Q035 (image) - cause: `generation_error`
- question: What timeout is shown for the Full Regression stage in the CI pipeline figure of module 242?
- gold: 15 min (rf_training_module242.pptx p.4, gold rank 1)
- system: [1] The Full Regression timeout in the CI pipeline figure for module 242 is 15 minutes.
- proposed fix: Context contained the value but the generator paraphrased or picked a neighbouring value. Add an instruction to copy values with units exactly; use the optimised prompt.
